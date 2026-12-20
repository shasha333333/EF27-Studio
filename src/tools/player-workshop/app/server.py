# -*- coding: utf-8 -*-
"""球员工坊本地 HTTP API + 静态前端托管。

前端独立目录：`src/tools/player-workshop/frontend/`。
启动：
    python -B src/tools/player-workshop/app/server.py
然后浏览器打开 http://127.0.0.1:8765/ 。

接口（详见 data/handoff/player-workshop-ui-api.md）：
    GET  /api/state
    GET  /api/cards
    POST /api/action  {"action": "...", "payload": {...}}
"""
import argparse
import base64
import io
import json
import mimetypes
import os
import shutil
import subprocess
import sys
import threading
import time
import webbrowser
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

HERE = Path(__file__).resolve().parent
LAB = HERE / 'lab'
for _p in (str(LAB), str(HERE)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import store  # noqa: E402
import draft as D  # noqa: E402
import commit as _commit  # noqa: E402
import faces as _faces  # noqa: E402
import backups as _backups  # noqa: E402
from core import cards as _cards  # noqa: E402
from core import pack as _pack  # noqa: E402
from core import shop as _shop  # noqa: E402
from PIL import Image  # noqa: E402

FRONTEND = HERE.parent / 'frontend'
STATE_LOCK = threading.RLock()
STATE = {'cards': [], 'current': None, 'target': None, 'draft': None,
         'card_draft': None, 'view': None, 'loaded': False}
FACE_IMAGES = {}
COMMIT_PROGRESS = {'active': False, 'done': True, 'stage': '', 'text': '',
                   'steps': [], 'started': None, 'finished': None,
                   'result': None, 'error': None}
_BOOSTER_NAMES = None
_BOOSTER_AMOUNTS = None


def _booster_names():
    global _BOOSTER_NAMES
    if _BOOSTER_NAMES is None:
        try:
            doc = json.loads((HERE / 'data' / 'booster-names.json').read_text(encoding='utf-8'))
            _BOOSTER_NAMES = doc.get('names') or {}
        except (OSError, ValueError):
            _BOOSTER_NAMES = {}
    return _BOOSTER_NAMES


def _booster_amounts():
    global _BOOSTER_AMOUNTS
    if _BOOSTER_AMOUNTS is None:
        try:
            doc = json.loads((HERE / 'data' / 'booster-amounts.json').read_text(encoding='utf-8'))
            _BOOSTER_AMOUNTS = doc.get('amounts') or {}
        except (OSError, ValueError):
            _BOOSTER_AMOUNTS = {}
    return _BOOSTER_AMOUNTS


def _load_cards():
    cards = _cards.load_cards()
    try:
        overview = {str(c['card_id']): c for c in store.cards_overview()}
    except Exception:
        overview = {}
    for c in cards:
        st = overview.get(str(c['id']))
        if c.get('tool_card') and st is not None:
            bad = (not st.get('in_cpk')) or (not st.get('in_managed')) or (not st.get('in_team'))
            c['inconsistent'] = bool(bad)
            c['disabled'] = bool(bad)
            c['component_status'] = {
                'in_cpk': bool(st.get('in_cpk')),
                'in_managed': bool(st.get('in_managed')),
                'in_team': bool(st.get('in_team')),
                'installed': bool(st.get('installed')),
                'enabled': bool(st.get('enabled')),
            }
        else:
            c['inconsistent'] = False
            c['disabled'] = False
    STATE['cards'] = cards
    cur = STATE.get('current')
    if cur is not None:
        row = next((c for c in cards if str(c['id']) == str(cur)), None)
        if row is None or row.get('disabled'):
            STATE['current'] = None
            STATE['card_draft'] = None
            STATE['view'] = None
            if STATE.get('target') == 'card':
                STATE['target'] = None
    try:
        STATE['designs'] = [{'label': label, 'style': int(style)}
                            for label, style in D.design_choices()]
    except Exception:
        STATE['designs'] = STATE.get('designs') or []


def _draft_dict(d):
    if d is None:
        return None
    out = asdict(d)
    img_keys = sorted((getattr(d, 'images', None) or {}).keys())
    for key in ('images',):
        out.pop(key, None)
    out['image_keys'] = img_keys
    for key in ('layout', 'original', 'sources'):
        out[key] = out.get(key) or {}
    return out


def _draft_target():
    if STATE['target'] == 'card':
        return STATE['card_draft']
    return STATE['draft']


def _state():
    if not STATE['loaded']:
        _load_cards()
        STATE['loaded'] = True
    try:
        running = bool(store.game_running())
    except Exception:
        running = False
    return {
        'cards': STATE['cards'],
        'current': STATE['current'],
        'target': STATE['target'],
        'draft': _draft_dict(STATE['draft']),
        'card_draft': _draft_dict(STATE['card_draft']),
        'view': STATE['view'],
        'game_running': running,
        'booster_names': _booster_names(),
        'booster_amounts': _booster_amounts(),
        'designs': STATE.get('designs') or [],
        'ui_zoom': _ui_zoom(),
        'api': {'host': '127.0.0.1', 'frontend': str(FRONTEND)},
    }


def _ui_zoom():
    try:
        doc = json.loads((HERE / 'data' / 'ui-config.json').read_text(encoding='utf-8'))
        value = doc.get('ui_zoom', 'system')
        if isinstance(value, (int, float)):
            return float(value)
        return 'system'
    except Exception:
        return 'system'


def _require_draft():
    d = _draft_target()
    if d is None:
        raise RuntimeError('当前没有可编辑的草稿/真卡缓冲')
    return d


def _select_card(cid):
    cid = str(cid)
    _load_cards()
    if not any(str(c['id']) == cid for c in STATE['cards']):
        raise RuntimeError('卡表里没有这张卡：%s' % cid)
    STATE['view'] = store.card_view(int(cid))
    try:
        STATE['card_draft'] = D.from_card(int(cid))
    except Exception:
        comp = (STATE['view'] or {}).get('component')
        if isinstance(comp, dict) and not (STATE['view'] or {}).get('in_cpk'):
            raise RuntimeError('组件与 CPK/存档不一致，已灰显，不再读取：%s' % cid)
        raise
    STATE['current'] = cid
    STATE['target'] = 'card'


def _draft_from_component(cid, comp):
    """卡不在 live cpk、但 components 里有编辑配方时的只读/可编辑缓冲。"""
    info = store.split_id(int(cid))
    style = int(comp.get('style') or info.get('style') or 0x50)
    agent = int(comp.get('agent') or info.get('agent') or 0)
    person = int(comp.get('person') or info.get('person') or 0)
    base = D.default_data(style)
    edit = comp.get('edit') or {}
    d = D.Draft(created=D.time.strftime('%Y-%m-%dT%H:%M:%S'), mode='card',
                card_id=int(cid), name=comp.get('name') or '',
                short=comp.get('short') or (comp.get('name') or '')[:20],
                style=style, style_touched=True, agent=agent,
                person_mode='reuse', person_final=person,
                design_name=comp.get('design_name') or '')
    d.record = dict(base['record'])
    d.record.update(edit.get('fields') or {})
    d.apt = dict(base['apt'])
    d.apt.update(edit.get('apt') or {})
    d.abilities = dict(base['abilities'])
    for k, v in (edit.get('abilities') or {}).items():
        try:
            name = D.INDEX_TO_ATTR.get(int(k))
        except (TypeError, ValueError):
            name = None
        if name:
            d.abilities[name] = int(v)
    d.skills = list(edit.get('skills') or [])
    d.com = list(edit.get('com') or [])
    d.appearance = dict(base['appearance'])
    d.appearance.update(edit.get('app') or {})
    d.data_mode = 'card'
    d.data_from = int(cid)
    d.appearance_mode = 'card'
    d.appearance_from = int(cid)
    d.art_from = int(cid)
    d.prefill = {'mode': 'component', 'data_from': int(cid), 'from_card': int(cid)}
    d.original = {
        'record': dict(d.record), 'apt': dict(d.apt),
        'abilities': dict(d.abilities), 'skills': list(d.skills),
        'com': list(d.com), 'appearance': dict(d.appearance),
    }
    d.sources = {'name': 'card', 'short': 'card', 'design_name': 'card',
                 'skills': 'card', 'com': 'card'}
    for key in d.record:
        d.sources['record.' + key] = 'card'
    for key in d.apt:
        d.sources['apt.' + key] = 'card'
    for key in d.abilities:
        d.sources['abilities.' + key] = 'card'
    for key in d.appearance:
        d.sources['appearance.' + key] = 'card'
    return d


def _search_people(payload):
    q = str(payload.get('query') or '').strip()
    if not q:
        raise RuntimeError('query 不能为空')
    return store.find_people(q)


def _set_field(payload):
    d = _require_draft()
    path = str(payload.get('path') or '')
    value = payload.get('value')
    if not path:
        raise RuntimeError('path 不能为空')
    if path in ('name', 'short', 'design_name', 'subtype', 'agent_mode'):
        setattr(d, path, value)
    elif path in ('style', 'agent'):
        iv = int(value)
        if path == 'agent':
            lo, hi = store.AGENT_RANGE
            if not lo <= iv <= hi:
                raise RuntimeError('agent 只能用本工坊号段 %d..%d' % (lo, hi))
        setattr(d, path, iv)
        if path == 'style':
            d.style_touched = True
    elif path == 'style_touched':
        d.style_touched = bool(value)
    elif path in ('data_mode', 'person_mode', 'appearance_mode'):
        if path == 'appearance_mode':
            value = {'current': 'custom', 'person': 'person_card'}.get(value, value)
        setattr(d, path, value)
    elif path in ('data_from', 'art_from', 'appearance_from', 'save_from'):
        setattr(d, path, None if value in (None, '') else int(value))
    elif '.' in path:
        group, _, key = path.partition('.')
        if group == 'models':
            D.set_model(d, key, int(value))
        elif group == 'layout':
            d.layout = dict(d.layout or {})
            d.layout[key] = value
        else:
            D.set_value(d, path, int(value), 'user')
    else:
        raise RuntimeError('不支持的字段路径：%s' % path)
    d.sources[path] = 'user'
    d.dirty = True


def _validate_draft():
    d = _require_draft()
    return D.validate_draft(d)


def _commit_draft():
    if STATE['target'] != 'draft' or STATE['draft'] is None:
        raise RuntimeError('没有可出卡的新建草稿')
    if store.game_running():
        raise RuntimeError('游戏正在运行，写入被拒绝')
    d = STATE['draft']
    COMMIT_PROGRESS.clear()
    COMMIT_PROGRESS.update({
        'active': True, 'done': False, 'stage': 'T1',
        'text': '开始出卡…', 'steps': [], 'started': time.strftime('%H:%M:%S'),
        'finished': None, 'result': None, 'error': None})

    def progress(stage, text):
        COMMIT_PROGRESS['stage'] = stage
        COMMIT_PROGRESS['text'] = text
        COMMIT_PROGRESS['steps'].append({
            'stage': stage, 'text': text, 'time': time.strftime('%H:%M:%S')})

    try:
        try:
            if isinstance(d.layout, dict) and any(k in d.layout for k in ('scale', 'x', 'y')):
                d.layout = _face_layout(draft=d)
        except Exception:
            pass
        res = _commit.run(d, allow_no_face=True, progress=progress)
        COMMIT_PROGRESS['result'] = {
            'ok': bool(res.get('ok')), 'card_id': res.get('card_id'),
            'error': res.get('error')}
        if not res.get('ok'):
            return res
        STATE['draft'] = None
        STATE['target'] = None
        STATE['current'] = None
        STATE['card_draft'] = None
        STATE['view'] = None
        FACE_IMAGES.pop('@draft', None)
        _clear_saved_draft()
        _load_cards()
        cid = res.get('card_id')
        if cid:
            try:
                _select_card(cid)
                _load_cards()
            except Exception:
                pass
        res['state'] = _state()
        return res
    except Exception as exc:
        COMMIT_PROGRESS['error'] = str(exc)
        raise
    finally:
        COMMIT_PROGRESS['active'] = False
        COMMIT_PROGRESS['done'] = True
        COMMIT_PROGRESS['finished'] = time.strftime('%H:%M:%S')


def _apply_card_changes(payload):
    if STATE['current'] is None or STATE['card_draft'] is None:
        raise RuntimeError('没有选中的真卡')
    if STATE['view'] and not STATE['view'].get('in_cpk'):
        return {'ok': False,
                'error': '这张卡不在 live CPK 的 Player.bin 里（目前只有 components 配方）；'
                         '当前只能编辑内存草稿，写回前请先重放组件或恢复 CPK。',
                'state': _state()}
    if store.game_running():
        raise RuntimeError('游戏正在运行，写入被拒绝')
    d = STATE['card_draft']
    if 'name' in payload:
        d.name = str(payload['name'])
        d.sources['name'] = 'user'
    if 'short' in payload:
        d.short = str(payload['short'])
        d.sources['short'] = 'user'
    if isinstance(payload.get('abilities'), dict):
        for k, v in payload['abilities'].items():
            d.abilities[k] = int(v)
        d.sources['abilities'] = 'user'
    if 'edit' in payload and isinstance(payload['edit'], dict):
        # 原始 edit 由前端按接口文档传入时直接使用
        pass
    chk = D.validate_draft(d)
    if chk.get('errors'):
        return {'ok': False, 'error': '校验失败', 'warnings': chk.get('warnings'), 'errors': chk['errors']}
    edit = payload.get('edit')
    if not isinstance(edit, dict):
        edit = D.edit_payload(d)
    name = d.name if d.sources.get('name') == 'user' else None
    short = d.short if d.sources.get('short') == 'user' else None
    if not edit and name is None and short is None:
        return {'ok': False, 'error': '没有修改'}
    res = store.update_card(int(STATE['current']), name=name, short=short, edit=edit,
                            dry_run=bool(payload.get('dry_run', False)))
    if not payload.get('dry_run', False):
        _select_card(STATE['current'])
        _load_cards()
        res['state'] = _state()
    return res


def _discard():
    if STATE['target'] == 'draft':
        STATE['draft'] = None
        STATE['target'] = None
        FACE_IMAGES.pop('@draft', None)
    elif STATE['current'] is not None:
        STATE['card_draft'] = D.from_card(int(STATE['current']))
    return {'ok': True, 'state': _state()}


def _delete_card(payload):
    cid = str(payload.get('id') or STATE['current'] or '')
    if not cid:
        raise RuntimeError('缺少卡号')
    if store.game_running():
        raise RuntimeError('游戏正在运行，写入被拒绝')
    p = subprocess.run([sys.executable, '-B', str(LAB / 'cli.py'), 'remove', cid],
                       capture_output=True, text=True, encoding='utf-8', errors='replace')
    if p.returncode != 0:
        return {'ok': False, 'error': (p.stderr or p.stdout or 'remove 失败').strip()}
    STATE['current'] = STATE['card_draft'] = STATE['view'] = None
    STATE['target'] = None
    _load_cards()
    return {'ok': True, 'output': p.stdout, 'state': _state()}


def _uninstall_face(payload):
    cid = str(payload.get('id') or STATE['current'] or '')
    if not cid:
        raise RuntimeError('缺少卡号')
    if store.game_running():
        raise RuntimeError('游戏正在运行，写入被拒绝')
    face_pack = Path(store.STUDIO) / 'src' / 'shared' / 'base' / 'libs' / 'facepack.py'
    p = subprocess.run([sys.executable, '-B', str(face_pack), '--card', cid, '--revert'],
                       capture_output=True, text=True, encoding='utf-8', errors='replace')
    if p.returncode != 0:
        return {'ok': False, 'error': (p.stderr or p.stdout or '卸卡面失败').strip()}
    return {'ok': True, 'output': p.stdout}


def _backup_action(payload):
    act = str(payload.get('action') or '')
    stamp = payload.get('stamp')
    if act == 'pair':
        res = store.backup_pairs()
    elif act == 'verify':
        res = _backups.verify(stamp)
    elif act == 'pin':
        res = _backups.pin(stamp, payload.get('reason') or '长期保留')
    elif act == 'unpin':
        res = _backups.unpin(stamp)
    elif act == 'delete':
        res = _backups.delete(stamp, dry_run=bool(payload.get('dry_run', True)))
    elif act == 'audit':
        res = _backups.audit(full=bool(payload.get('full', False)))
    elif act == 'prune':
        res = store.prune_backups(dry_run=bool(payload.get('dry_run', True)))
    elif act == 'rollback':
        if store.game_running():
            raise RuntimeError('游戏正在运行，回滚被拒绝')
        res = store.rollback(stamp=stamp, dry_run=bool(payload.get('dry_run', True)))
    elif act == 'backup_now':
        res = store.backup_now()
    else:
        raise RuntimeError('未知备份动作：%s' % act)
    return res


def _face_detail(payload):
    p = payload.get('person')
    if p is None:
        d = _draft_target()
        p = getattr(d, 'person_final', None) if d is not None else None
    if p is None:
        raise RuntimeError('缺少 person')
    return _faces.detail(int(p))


def _face_cid(payload):
    cid = str(payload.get('id') or STATE['current'] or '')
    if not cid:
        raise RuntimeError('缺少卡号')
    return cid


def _active_draft():
    if STATE.get('target') == 'draft' and STATE.get('draft') is not None:
        return STATE['draft']
    return None


def _saved_draft_dir():
    return HERE / 'data' / 'drafts' / 'current'


def _save_draft_to_disk():
    if STATE.get('target') != 'draft' or STATE.get('draft') is None:
        raise RuntimeError('当前没有可保存的新建草稿')
    d = STATE['draft']
    folder = _saved_draft_dir()
    imgdir = folder / 'images'
    if imgdir.exists():
        shutil.rmtree(imgdir, ignore_errors=True)
    imgdir.mkdir(parents=True, exist_ok=True)
    folder.mkdir(parents=True, exist_ok=True)
    doc = asdict(d)
    images = doc.pop('images', {}) or {}
    doc['image_keys'] = sorted(images.keys())
    (folder / 'draft.json').write_text(
        json.dumps(doc, ensure_ascii=False, indent=2, default=str), encoding='utf-8')
    saved = []
    for slot, img in images.items():
        try:
            img.save(str(imgdir / (slot + '.png')), 'PNG')
            saved.append(slot)
        except Exception:
            pass
    return {'path': str(folder / 'draft.json'), 'image_keys': sorted(saved),
            'saved_at': time.strftime('%Y-%m-%d %H:%M:%S')}


def _load_draft_from_disk():
    folder = _saved_draft_dir()
    js = folder / 'draft.json'
    if not js.is_file():
        raise RuntimeError('还没有保存的草稿')
    doc = json.loads(js.read_text(encoding='utf-8'))
    doc.pop('image_keys', None)
    fields = set(getattr(D.Draft, '__dataclass_fields__', {}).keys())
    d = D.Draft(**{k: v for k, v in doc.items() if k in fields})
    imgs = {}
    imgdir = folder / 'images'
    if imgdir.is_dir():
        for p in imgdir.glob('*.png'):
            try:
                imgs[p.stem] = Image.open(p).convert('RGBA')
            except Exception:
                pass
    d.images = imgs
    d.dirty = False
    return d


def _clear_saved_draft():
    try:
        shutil.rmtree(_saved_draft_dir(), ignore_errors=True)
    except Exception:
        pass


def _face_layout(cid=None, draft=None):
    d = draft
    if d is None:
        if STATE.get('target') == 'draft' and STATE.get('draft') is not None:
            d = STATE['draft']
        elif STATE['current'] is not None and str(STATE['current']) == str(cid):
            d = STATE['card_draft']
    lay = getattr(d, 'layout', None) if d is not None else None
    if isinstance(lay, dict) and any(isinstance(lay.get(k), dict) for k in ('_', '_l', 'land')):
        return lay
    if isinstance(lay, dict) and any(k in lay for k in ('scale', 'x', 'y')):
        try:
            zoom = float(lay.get('scale', 100)) / 100.0
            dx = float(lay.get('x', 0))
            dy = float(lay.get('y', 0))
            one = {'zoom': zoom, 'dx': dx, 'dy': dy}
            return {'_l': dict(one), '_': dict(one), 'land': dict(one)}
        except (TypeError, ValueError):
            pass
    return {}


def _draft_face_preview(draft, images, layout):
    """新建草稿预览：对齐加卡器的高精度卡面链路。

    加卡器 `render_high_res`：fetch_bundle 取卡级/agent 级/设计级资源 →
    `compose_layers(orig, {}, card_id=..., full=True, row=row)`。
    草稿没有真卡号，这里用 style+agent+person 造预览卡号；草稿上传层作为 overrides。
    """
    from cardrender import preview as pv
    pid = store.make_id(int(draft.style or 0), int(draft.agent or 0),
                        int(draft.person_final or 0))
    try:
        hide = not store.game_running()
    except Exception:
        hide = True
    orig = {}
    try:
        orig = pv.fetch_bundle(pid, hide_mods=hide) or {}
    except Exception:
        try:
            orig = pv.fetch_orig(pid, hide_mods=hide) or {}
        except Exception:
            orig = {}
    over = {k: v for k, v in images.items() if k in ('f01', 'f09', '_l', '_')}
    meta = {'design': pv.design_code_of(pid), 'agent': pv.agent_of(pid),
            'pid': pid, 'empty': False}
    rec = draft.record or {}
    pos = rec.get('position')
    posname = D.fields.POSITION_NAMES.get(pos, '') if pos is not None else ''
    boosters = [int(rec.get(k) or 0) for k in ('booster0', 'booster1', 'booster2')]
    row = {'ovr': getattr(draft, 'ovr', '') or '', 'position': posname,
           'name': draft.name or '', 'stars': 0,
           'club': str(rec.get('club') or 0),
           'type': _card_type_of(pid),
           'nt': 0, 'nation': int(rec.get('nation') or 0),
           'boosters': any(boosters), 'booster_ids': boosters}
    before = pv.compose_layers(orig, {}, (240, 340), card_id=pid, full=True,
                               date=False, layout=layout or {}, row=row)
    after = pv.compose_layers(orig, over, (240, 340), card_id=pid, full=True,
                              date=False, layout=layout or {}, row=row)
    return before, after, meta


def _card_type_of(pid):
    from cardrender import render as rd
    return rd.card_type(pid)


def _png_url(img):
    buf = io.BytesIO()
    img.save(buf, 'PNG')
    return 'data:image/png;base64,' + base64.b64encode(buf.getvalue()).decode('ascii')


def _face_preview(payload):
    draft = _active_draft()
    if draft is not None and not payload.get('id') and STATE.get('current') is None:
        images = dict(getattr(draft, 'images', None) or FACE_IMAGES.get('@draft') or {})
        layout = _face_layout(draft=draft)
        before, after, meta = _draft_face_preview(draft, images, layout)
        return {'before': _png_url(before), 'after': _png_url(after),
                'kind': 'draft', 'layout': layout, 'slots': list(_shop.TOOL_UI_KEYS),
                'empty': meta['empty'], 'design': meta['design'], 'agent': meta['agent']}
    cid = _face_cid(payload)
    images = dict(FACE_IMAGES.get(cid) or {})
    layout = _face_layout(cid)
    kind = _shop.card_kind(int(cid))
    if kind == 'tool':
        before, after = _shop.tool_compare(int(cid), images, layout=layout)
    else:
        before, after = _shop.compare(int(cid), images, layout=layout)
    return {'before': _png_url(before), 'after': _png_url(after),
            'kind': kind, 'layout': layout,
            'slots': list(_shop.TOOL_UI_KEYS) if kind == 'tool'
            else (['f', '_l', '_'] if _shop.is_custom(int(cid)) else [])}


def _face_upload(payload):
    draft = _active_draft()
    if draft is not None and not payload.get('id') and STATE.get('current') is None:
        cid = '@draft'
    else:
        cid = _face_cid(payload)
    slot = str(payload.get('slot') or '_l')
    raw = str(payload.get('data') or '')
    if ',' in raw:
        raw = raw.split(',', 1)[1]
    if not raw:
        raise RuntimeError('上传数据为空')
    img = Image.open(io.BytesIO(base64.b64decode(raw))).convert('RGBA')
    FACE_IMAGES.setdefault(cid, {})[slot] = img
    if cid == '@draft' and draft is not None:
        draft.images = dict(getattr(draft, 'images', None) or {})
        draft.images[slot] = img.copy()
        draft.sources['images.' + slot] = 'user'
        draft.dirty = True
    return {'slot': slot, 'id': cid, 'size': list(img.size)}


def _face_clear(payload):
    draft = _active_draft()
    if draft is not None and not payload.get('id') and STATE.get('current') is None:
        cid = '@draft'
    else:
        cid = _face_cid(payload)
    slot = str(payload.get('slot') or '')
    if slot:
        FACE_IMAGES.get(cid, {}).pop(slot, None)
    else:
        FACE_IMAGES.pop(cid, None)
    if cid == '@draft' and draft is not None:
        imgs = getattr(draft, 'images', None) or {}
        if slot:
            imgs.pop(slot, None)
        else:
            imgs = {}
        draft.images = imgs
        if slot:
            draft.sources.pop('images.' + slot, None)
        draft.dirty = True
    return {'id': cid, 'slot': slot}


def _face_build(payload):
    if _active_draft() is not None and not payload.get('id') and STATE.get('current') is None:
        raise RuntimeError('新建草稿尚未出卡，不能直接出卡面包；请先确认出卡或选中真卡')
    if store.game_running():
        raise RuntimeError('游戏正在运行，写入被拒绝')
    cid = _face_cid(payload)
    images = dict(FACE_IMAGES.get(cid) or {})
    if not images:
        raise RuntimeError('先上传至少一张卡面图片')
    cid_int = int(cid)
    kind = _shop.card_kind(cid_int)
    layout = _face_layout(cid)
    if kind == 'tool':
        imgs = {k: v for k, v in images.items() if k in _shop.TOOL_UI_KEYS}
        if not imgs:
            raise RuntimeError('本工坊卡面只接受 f01/f04/m06/m01/f09/_l/_ 槽位')
    elif _shop.is_custom(cid_int):
        imgs = {k: v for k, v in images.items() if k in ('f', '_l', '_')}
        if not imgs:
            raise RuntimeError('自制卡只接受 f/_l/_ 槽位')
    else:
        imgs = images
    dst = _pack.mod_dir()
    dst.mkdir(parents=True, exist_ok=True)
    if kind == 'tool':
        files, items = _shop.tool_make_container(
            cid_int, imgs, dst, design=_shop._design_code(cid_int), layout=layout)
    elif _shop.is_custom(cid_int):
        files, items = _shop.make_container(cid_int, imgs, dst, layout=layout)
    else:
        files, items = _pack.make_container(cid_int, imgs, dst, layout=layout)
    return {'files': [str(f) for f in files], 'count': len(items)}


def _handle_action(name, payload):
    if name == 'init':
        _load_cards()
        STATE['loaded'] = True
        return {'ok': True, 'state': _state()}
    if name == 'refreshCards':
        _load_cards()
        return {'ok': True, 'state': _state()}
    if name == 'selectCard':
        _select_card(payload.get('id'))
        return {'ok': True, 'state': _state()}
    if name == 'searchPerson':
        return {'ok': True, 'data': _search_people(payload), 'state': _state()}
    if name == 'applyPerson':
        style = int(payload.get('style') or 0x50)
        d = D.from_person(int(payload['person']), style,
                          query=str(payload.get('query') or ''))
        STATE['draft'] = d
        STATE['target'] = 'draft'
        STATE['current'] = None
        STATE['card_draft'] = None
        STATE['view'] = None
        FACE_IMAGES.pop('@draft', None)
        for key in ('data_mode', 'person_mode', 'data_from', 'art_from',
                    'appearance_from', 'save_from'):
            if key in payload:
                _set_field({'path': key, 'value': payload.get(key)})
        return {'ok': True, 'state': _state()}
    if name == 'saveDraft':
        return {'ok': True, 'data': _save_draft_to_disk(), 'state': _state()}
    if name == 'selectDraft':
        if STATE.get('draft') is None:
            d = _load_draft_from_disk()
            STATE['draft'] = d
            FACE_IMAGES['@draft'] = dict(d.images or {})
        STATE['target'] = 'draft'
        STATE['current'] = None
        STATE['view'] = None
        return {'ok': True, 'state': _state()}
    if name == 'setDraftField':
        _set_field(payload)
        return {'ok': True, 'state': _state()}
    if name == 'setSkills':
        d = _require_draft()
        d.skills = list(payload.get('names') or [])
        d.sources['skills'] = 'user'
        d.dirty = True
        return {'ok': True, 'state': _state()}
    if name == 'setCom':
        d = _require_draft()
        d.com = list(payload.get('names') or [])
        d.sources['com'] = 'user'
        d.dirty = True
        return {'ok': True, 'state': _state()}
    if name == 'setModel':
        d = _require_draft()
        D.set_model(d, str(payload['key']), int(payload['value']))
        d.sources['appearance.' + str(payload['key'])] = 'user'
        d.dirty = True
        return {'ok': True, 'state': _state()}
    if name == 'validateDraft':
        return {'ok': True, 'data': _validate_draft(), 'state': _state()}
    if name == 'commitDraft':
        res = _commit_draft()
        if 'state' not in res:
            res['state'] = _state()
        return res
    if name == 'applyCardChanges':
        res = _apply_card_changes(payload)
        if 'state' not in res:
            res['state'] = _state()
        return res
    if name == 'discardDraft':
        return _discard()
    if name == 'deleteCard':
        return _delete_card(payload)
    if name == 'uninstallFace':
        res = _uninstall_face(payload)
        if res.get('ok'):
            res['state'] = _state()
        return res
    if name == 'openFaces':
        return {'ok': True, 'data': _face_detail(payload), 'state': _state()}
    if name == 'openBackups':
        return {'ok': True, 'data': store.backup_pairs(), 'state': _state()}
    if name == 'backupAction':
        res = _backup_action(payload)
        return {'ok': True, 'data': res, 'state': _state()}
    if name == 'facePreview':
        return {'ok': True, 'data': _face_preview(payload), 'state': _state()}
    if name == 'faceUpload':
        return {'ok': True, 'data': _face_upload(payload), 'state': _state()}
    if name == 'faceClear':
        return {'ok': True, 'data': _face_clear(payload), 'state': _state()}
    if name == 'faceFields':
        person = payload.get('person')
        key = payload.get('key')
        if person is None:
            d = _draft_target()
            person = getattr(d, 'person_final', None) if d is not None else None
        if person is None or not key:
            raise RuntimeError('缺少 person 或 key')
        return {'ok': True, 'data': _faces.appearance_fields(int(person), str(key)),
                'state': _state()}
    if name == 'revertCardFace':
        cid = str(payload.get('id') or STATE['current'] or '')
        if not cid:
            raise RuntimeError('缺少卡号')
        if store.game_running():
            raise RuntimeError('游戏正在运行，写入被拒绝')
        res = _pack.revert(int(cid))
        return {'ok': True, 'data': res, 'state': _state()}
    if name == 'buildCardFace':
        return {'ok': True, 'data': _face_build(payload), 'state': _state()}
    if name in ('openWizard', 'showDraft', 'showHelp'):
        raise RuntimeError('动作 %s 由前端本地处理或尚未接入后端' % name)
    raise RuntimeError('未知动作：%s' % name)


class Handler(BaseHTTPRequestHandler):
    server_version = 'EF27Workshop/1.0'

    def log_message(self, fmt, *args):
        sys.stderr.write('[workshop-api] ' + (fmt % args) + '\n')

    def _send(self, status, body, ctype='application/json; charset=utf-8'):
        self.send_response(status)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status, obj):
        self._send(status, json.dumps(obj, ensure_ascii=False, default=str).encode('utf-8'))

    def do_GET(self):
        path = urlparse(self.path).path
        try:
            if path == '/api/commit-progress':
                self._json(200, {'ok': True, 'progress': COMMIT_PROGRESS})
                return
            if path == '/api/state':
                with STATE_LOCK:
                    self._json(200, {'ok': True, 'state': _state()})
                return
            if path == '/api/cards':
                with STATE_LOCK:
                    _load_cards()
                    self._json(200, {'ok': True, 'cards': STATE['cards']})
                return
            if path == '/api/health':
                self._json(200, {'ok': True, 'frontend': str(FRONTEND)})
                return
            # 静态前端
            rel = path.lstrip('/') or 'index.html'
            root = FRONTEND.resolve()
            target = (root / rel).resolve()
            if root not in target.parents and target != root:
                self._send(403, b'forbidden', 'text/plain; charset=utf-8')
                return
            if not target.is_file():
                self._send(404, b'not found', 'text/plain; charset=utf-8')
                return
            ctype = mimetypes.guess_type(str(target))[0] or 'application/octet-stream'
            if ctype.startswith('text/') or ctype in ('application/javascript', 'application/json'):
                ctype += '; charset=utf-8'
            self._send(200, target.read_bytes(), ctype)
        except Exception as exc:  # noqa: BLE001
            self._json(500, {'ok': False, 'error': str(exc)})

    def do_POST(self):
        if urlparse(self.path).path != '/api/action':
            self._json(404, {'ok': False, 'error': 'not found'})
            return
        try:
            n = int(self.headers.get('Content-Length') or 0)
            if n <= 0 or n > 10 * 1024 * 1024:
                raise RuntimeError('请求体为空或过大')
            req = json.loads(self.rfile.read(n).decode('utf-8'))
            name = str(req.get('action') or '')
            payload = req.get('payload') or {}
            if not isinstance(payload, dict):
                raise RuntimeError('payload 必须是对象')
            with STATE_LOCK:
                res = _handle_action(name, payload)
            if 'state' in res and res['state'] is not None:
                res['state'] = res['state']
            self._json(200, res)
        except Exception as exc:  # noqa: BLE001
            self._json(200, {'ok': False, 'error': str(exc)})


def main(argv=None):
    ap = argparse.ArgumentParser(description='球员工坊本地 API / 静态前端服务')
    ap.add_argument('--host', default='127.0.0.1')
    ap.add_argument('--port', type=int, default=int(os.environ.get('EF27_WORKSHOP_PORT', '8765')))
    ap.add_argument('--no-open', action='store_true', help='启动后不自动打开浏览器')
    args = ap.parse_args(argv)
    if not FRONTEND.is_dir():
        print('[workshop-api] 前端目录不存在：%s' % FRONTEND)
    httpd = ThreadingHTTPServer((args.host, args.port), Handler)
    url = 'http://%s:%d/' % (args.host, args.port)
    print('[workshop-api] %s' % url)
    print('[workshop-api] frontend: %s' % FRONTEND)
    if not args.no_open:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()


if __name__ == '__main__':
    main()
