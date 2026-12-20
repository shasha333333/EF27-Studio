# -*- coding: utf-8 -*-
"""本地改动组件库（cpk 原生改动）：按组件存放，作者更新后逐个重放。

设计要点
--------
1. **按组件拆分**：一个组件 = 一个可独立分发的小改动（一个文件 ``components/<id>.json``）。
   组件之间不共享状态，分发时只发那一个 json（配本库的 runner）。
2. **只存配方不存整包**：作者更新会整包替换 live cpk，存改好的包没意义；
   这里存「哪张表的哪条 id 改成什么」，更新后重放。
3. **冲突显式报错**：两个组件改同一条记录且值不同 → 直接停，不猜。
4. **基线快照**：每次真正写盘前把「作者原版」留在 ``_data/local-mods/base/``，
   关掉某个组件时可以用 ``--rebuild`` 从基线重放，而不是在旧补丁上叠。
5. **幂等**：``state.json`` 记着组件集摘要 + 应用后的哈希，一致就 0.1 秒跳过。
6. **fail-closed**：表路径/宽度、cpk 格式、登记字段任何一处不符预期，都在写盘前停。

组件文件格式（``components/*.json``）
------------------------------------
    {
      "format": "ef27-cpk-component-v1",
      "id": "coach-booster-944",
      "title": "增能 944 改为 +5",
      "kind": "cpk-native",          // cpk-native | mod-pak | save-db
      "version": 1,
      "enabled": true,
      "order": 10,
      "tables": ["common/etc/pesdb/CoachBooster.bin"],
      "edits": {"booster": [{"id": 944, "amount": 5, "attr": 1}]},
      "dist": {"shareable": true, "requires": ["..."], "note": "..."}
    }

``kind`` 不是 ``cpk-native`` 的组件不会被重放（mod-pak 走 ``work/ef27-mod-pack`` 打包，
save-db 走存档工具），这里只列出来做提示。
"""
import hashlib
import json
import os
import re
import shutil
import socket
import sys
import tempfile
import time
import zipfile

import save_backup

HERE = os.path.dirname(os.path.abspath(__file__))


def _find_studio(start):
    d = os.path.abspath(start)
    for _ in range(8):
        if os.path.isfile(os.path.join(d, 'src', 'shared', 'base', 'libs', 'local_mods.py')):
            return d
        parent = os.path.dirname(d)
        if parent == d:
            break
        d = parent
    return None


STUDIO = _find_studio(HERE)


def _find_root(start):
    """往上找含 game/cpk 与 data 的目录；找不到退回「上两级」。"""
    env = os.environ.get('EF27_GAME_ROOT')
    if env and os.path.isdir(os.path.join(env, 'game', 'cpk')):
        return os.path.abspath(env)
    if STUDIO:
        try:
            with open(os.path.join(STUDIO, 'root-path.txt'), encoding='utf-8') as fh:
                raw = fh.read().strip().strip('"')
        except OSError:
            raw = ''
        if raw and os.path.isdir(os.path.join(raw, 'game', 'cpk')) and os.path.isdir(os.path.join(raw, 'data')):
            return os.path.abspath(raw)
    d = start
    for _ in range(8):
        if os.path.isdir(os.path.join(d, 'game', 'cpk')) and os.path.isdir(os.path.join(d, 'data')):
            return d
        nd = os.path.dirname(d)
        if nd == d:
            break
        d = nd
    raise RuntimeError('找不到游戏根目录（需要 game/cpk 与 data）：设置 EF27_GAME_ROOT 或在 Studio 根目录写 root-path.txt')


ROOT = _find_root(HERE)
DATA_ROOT = STUDIO or os.path.dirname(os.path.dirname(HERE))
BASE_LIBS = os.path.join(STUDIO, 'src', 'shared', 'base', 'libs') if STUDIO else HERE
for _p in (os.path.join(ROOT, 'runtime'), BASE_LIBS):
    if os.path.isdir(_p) and _p not in sys.path:
        sys.path.insert(0, _p)

# 这些 import 依赖 ROOT 生效后再做
_native = None


def _nc():
    global _native
    if _native is None:
        import native_cpk
        _native = native_cpk
    return _native


def _live_publish():
    import live_publish
    return live_publish


def _cle():
    import coach_link_edit
    return coach_link_edit


MODS_DIR = BASE_LIBS
COMPONENTS_DIR = os.path.join(MODS_DIR, 'components')
RECIPE = os.path.join(MODS_DIR, 'recipe.json')          # 单文件旧格式，仅作兼容
STATE_DIR = os.path.join(DATA_ROOT, 'data', 'local-mods')
STATE = os.path.join(STATE_DIR, 'state.json')
BASE_DIR = os.path.join(STATE_DIR, 'base')
BACKUP_DIR = os.path.join(DATA_ROOT, 'data', 'backups', 'local-mods')
INSTALLED = os.path.join(ROOT, 'data', 'gateway', 'pc-installed.json')
SAVE = os.path.join(ROOT, 'data', 'gateway', 'my-team.sqlite3')

DEFAULT_LIVE = 'dt870_console_win.cpk'
PESDB = 'common/etc/pesdb/'
BOOSTER = PESDB + 'CoachBooster.bin'
LINK = PESDB + 'CoachLink.bin'
GATEWAY_PORT = 8086


# ---------------------------------------------------------------- 基础工具

def sha256(data):
    if isinstance(data, str):
        h = hashlib.sha256()
        with open(data, 'rb') as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b''):
                h.update(chunk)
        return h.hexdigest()
    return hashlib.sha256(data).hexdigest()


def _root_relative(path):
    try:
        return os.path.relpath(path, ROOT)
    except ValueError:
        return os.path.abspath(path)


def _manifest_live_cpk(manifest_path):
    """只读 manifest 前 256 KB 抓 live_cpk，避免解析 21 MB 的 json。"""
    try:
        with open(manifest_path, 'rb') as fh:
            head = fh.read(256 * 1024)
    except OSError:
        return None
    m = re.search(rb'"live_cpk"\s*:\s*"([^"]+)"', head)
    return m.group(1).decode('utf-8') if m else None


def live_name():
    rel = ''
    try:
        with open(INSTALLED, encoding='utf-8') as fh:
            rel = json.load(fh).get('release') or ''
    except (OSError, ValueError):
        pass

    cands = []
    if rel:
        cands.append(os.path.join(ROOT, rel.replace('\\', os.sep)))
    base = os.path.join(ROOT, 'data', 'studio', 'pc-native', 'releases')
    if os.path.isdir(base):
        cands += [os.path.join(base, n) for n in sorted(os.listdir(base), reverse=True)]

    for d in cands:
        name = _manifest_live_cpk(os.path.join(d, 'manifest.json'))
        if name:
            return name
    return DEFAULT_LIVE


def live_path(name=None):
    return os.path.join(ROOT, 'game', 'cpk', name or live_name())


def game_running():
    try:
        with socket.create_connection(('127.0.0.1', GATEWAY_PORT), 0.3):
            return True
    except OSError:
        pass
    if os.name == 'nt':
        try:
            import subprocess
            out = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq eFootball.exe', '/NH'],
                                 capture_output=True, text=True, timeout=8).stdout or ''
            return 'eFootball.exe' in out
        except Exception:
            return False
    return False


# ---------------------------------------------------------------- 组件

def _component_paths():
    if not os.path.isdir(COMPONENTS_DIR):
        return []
    return [os.path.join(COMPONENTS_DIR, n) for n in sorted(os.listdir(COMPONENTS_DIR))
            if n.endswith('.json') and not n.startswith('.')]


def load_components():
    """读全部组件；没有组件时退回旧的单文件 recipe.json（当作一个 legacy 组件）。"""
    comps = []
    for path in _component_paths():
        with open(path, encoding='utf-8') as fh:
            doc = json.load(fh)
        if doc.get('format') != 'ef27-cpk-component-v1':
            raise RuntimeError('%s：组件格式不认识（%s）'
                               % (os.path.basename(path), doc.get('format')))
        if not doc.get('id'):
            raise RuntimeError('%s：缺少 id' % os.path.basename(path))
        doc['_file'] = os.path.basename(path)
        doc['_sha256'] = sha256(path)
        comps.append(doc)

    if not comps and os.path.isfile(RECIPE):
        with open(RECIPE, encoding='utf-8') as fh:
            doc = json.load(fh)
        comps.append({
            'format': 'ef27-cpk-component-v1',
            'id': 'legacy-recipe',
            'title': '旧版 recipe.json（建议拆成组件）',
            'kind': 'cpk-native',
            'version': 0,
            'enabled': True,
            'order': 999,
            'edits': {'booster': doc.get('booster') or [], 'link': doc.get('link') or []},
            '_file': 'recipe.json',
            '_sha256': sha256(RECIPE),
        })

    comps.sort(key=lambda d: (d.get('order', 100), d.get('_file') or ''))
    return comps


def components_digest(comps=None):
    comps = comps if comps is not None else load_components()
    h = hashlib.sha256()
    for c in comps:
        h.update(('%s|%s|%s|%s\n' % (c.get('id'), c.get('version'), c.get('enabled', True),
                                     c.get('_sha256', ''))).encode('utf-8'))
    return h.hexdigest()


def find_component(cid):
    for c in load_components():
        if c.get('id') == cid:
            return c
    raise RuntimeError('没有这个组件：%s' % cid)


def merge_edits(comps):
    """把启用的 cpk-native 组件合并成一组编辑；同一条记录冲突就报错。"""
    booster, link, conflicts = {}, {}, []
    for c in comps:
        if not c.get('enabled', True):
            continue
        if (c.get('kind') or 'cpk-native') != 'cpk-native':
            continue
        edits = c.get('edits') or {}
        for item in edits.get('booster') or []:
            cid = int(item['id'])
            want = {'id': cid, 'amount': int(item.get('amount', 0)),
                    'attr': int(item.get('attr', 0)), '_from': c['id']}
            if cid in booster and (booster[cid]['amount'], booster[cid]['attr']) != (want['amount'], want['attr']):
                conflicts.append('coach-booster %d：%s(+%d) vs %s(+%d)' % (
                    cid, booster[cid]['_from'], booster[cid]['amount'], c['id'], want['amount']))
                continue
            booster.setdefault(cid, want)
        for item in edits.get('link') or []:
            lid = int(item['id'])
            rec = str(item.get('record', '')).lower()
            if len(rec) != 16:
                raise RuntimeError('组件 %s：联动 %d 的 record 不是 8 字节' % (c['id'], lid))
            want = {'id': lid, 'record': rec, 'note': item.get('note', ''), '_from': c['id']}
            if lid in link and link[lid]['record'] != rec:
                conflicts.append('coachlink %d：%s(%s) vs %s(%s)' % (
                    lid, link[lid]['_from'], link[lid]['record'], c['id'], rec))
                continue
            link.setdefault(lid, want)
    if conflicts:
        raise RuntimeError('组件冲突（同一条记录两个组件给了不同的值）：\n  - ' + '\n  - '.join(conflicts))
    return {'booster': [booster[k] for k in sorted(booster)],
            'link': [link[k] for k in sorted(link)]}


def describe_components(comps):
    """逐组件给人话；返回 [(id, title, lines)]。"""
    out = []
    for c in comps:
        lines = []
        kind = c.get('kind') or 'cpk-native'
        if kind != 'cpk-native':
            note = (c.get('dist') or {}).get('note') or ''
            lines.append('（%s 组件，不走 cpk 重放%s）' % (kind, '：' + note if note else ''))
            out.append((c['id'], c.get('title') or '', lines))
            continue
        for item in (c.get('edits') or {}).get('link') or []:
            lines.append('联动 %-5d %s' % (int(item['id']), _describe_record(bytes.fromhex(item['record']))))
        for item in (c.get('edits') or {}).get('booster') or []:
            lines.append('增能 %-5d +%d' % (int(item['id']), int(item.get('amount', 0))))
        out.append((c['id'], c.get('title') or '', lines))
    return out


_STYLES = None


def _styles():
    global _STYLES
    if _STYLES is None:
        try:
            _STYLES = _cle().styles_table()
        except Exception:
            _STYLES = {}
    return _STYLES


def _describe_record(rec):
    try:
        cle = _cle()
        d = cle.decode(rec, _styles())
        return '%s(%s) -> %s(%s)' % (d['src_style_name'], cle.fmt_pos(d['src_pos']),
                                     d['tgt_style_name'], cle.fmt_pos(d['tgt_pos']))
    except Exception:
        return rec.hex()


# ---------------------------------------------------------------- 基线

def base_file(name):
    return os.path.join(BASE_DIR, name)


def base_meta(name):
    p = base_file(name) + '.json'
    try:
        with open(p, encoding='utf-8') as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def capture_base(name, raw):
    """把「作者原版」留一份；同一哈希只留一次。"""
    os.makedirs(BASE_DIR, exist_ok=True)
    cur = sha256(raw)
    meta = base_meta(name)
    if meta.get('sha256') == cur and os.path.isfile(base_file(name)):
        return base_file(name)
    path = base_file(name)
    tmp = path + '.tmp'
    with open(tmp, 'wb') as fh:
        fh.write(raw)
    os.replace(tmp, path)
    with open(path + '.json', 'w', encoding='utf-8', newline='\n') as fh:
        json.dump({'live_cpk': name, 'sha256': cur,
                   'captured_at': time.strftime('%Y-%m-%dT%H:%M:%S')}, fh, ensure_ascii=False, indent=2)
        fh.write('\n')
    return path


def read_base(name):
    path = base_file(name)
    if not os.path.isfile(path):
        return None
    with open(path, 'rb') as fh:
        return fh.read()


# ---------------------------------------------------------------- 重放

def build(raw, edits):
    """把合并后的编辑套到 raw 上，返回 (新字节, 变更说明)。"""
    nc = _nc()
    cpk = nc.Cpk(raw)
    repl = {}
    msgs = []

    booster = edits.get('booster') or []
    if booster:
        cur = nc.unwrap(cpk.read(BOOSTER))
        if len(cur) % 4:
            raise RuntimeError('CoachBooster.bin 长度 %d 不是 4 的倍数：表结构可能变了，已停止'
                               % len(cur))
        blob = bytearray(cur)
        for item in booster:
            cid = int(item['id']) & 0x3FF
            want = (cid
                    | ((int(item.get('amount', 0)) & 31) << 10)
                    | ((int(item.get('attr', 0)) & 31) << 15))
            off = -1
            for i in range(0, len(blob) - 3, 4):
                if (int.from_bytes(blob[i:i + 4], 'little') & 0x3FF) == cid:
                    off = i
                    break
            if off < 0:
                blob.extend(want.to_bytes(4, 'little'))
                msgs.append('[%s] 增能 %d: 新包里没有，追加（+%d %s）'
                            % (item.get('_from', '?'), cid, (want >> 10) & 31, (want >> 15) & 31))
                continue
            old = int.from_bytes(blob[off:off + 4], 'little')
            if old == want:
                continue
            blob[off:off + 4] = want.to_bytes(4, 'little')
            msgs.append('[%s] 增能 %d: +%d -> +%d'
                        % (item.get('_from', '?'), cid, (old >> 10) & 31, (want >> 10) & 31))
        if bytes(blob) != cur:
            repl[BOOSTER] = nc.wrap(bytes(blob), cpk.read(BOOSTER))

    links = edits.get('link') or []
    if links:
        cur = nc.unwrap(cpk.read(LINK))
        if len(cur) % 8:
            raise RuntimeError('CoachLink.bin 长度 %d 不是 8 的倍数：表结构可能变了，已停止'
                               % len(cur))
        blob = bytearray(cur)
        for item in links:
            cid = int(item['id']) & 0x3FF
            rec = bytes.fromhex(item['record'])
            if len(rec) != 8:
                raise ValueError('联动 %d 的 record 不是 8 字节' % cid)
            if (rec[0] | ((rec[1] & 3) << 8)) != cid:
                raise ValueError('联动 %d 的 record 里 id 位对不上（%s）' % (cid, rec.hex()))
            off = -1
            for i in range(0, len(blob), 8):
                if (blob[i] | ((blob[i + 1] & 3) << 8)) == cid:
                    off = i
                    break
            if off < 0:
                blob.extend(rec)
                msgs.append('[%s] 联动 %d: 新包里没有，追加  %s'
                            % (item.get('_from', '?'), cid, _describe_record(rec)))
                continue
            old = bytes(blob[off:off + 8])
            if old == rec:
                continue
            blob[off:off + 8] = rec
            msgs.append('[%s] 联动 %d: %s -> %s  %s'
                        % (item.get('_from', '?'), cid, old.hex(), rec.hex(), _describe_record(rec)))
        if bytes(blob) != cur:
            repl[LINK] = nc.wrap(bytes(blob), cpk.read(LINK))

    if not repl:
        return raw, msgs

    out = cpk.replace(repl)
    chk = nc.Cpk(out)
    for table, wrapped in repl.items():
        if nc.unwrap(chk.read(table)) != nc.unwrap(wrapped):
            raise RuntimeError('回读不一致：%s' % table)
    return out, msgs


# ---------------------------------------------------------------- 状态 / 存档

def read_state():
    try:
        with open(STATE, encoding='utf-8') as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def write_state(doc):
    os.makedirs(STATE_DIR, exist_ok=True)
    tmp = STATE + '.tmp'
    with open(tmp, 'w', encoding='utf-8', newline='\n') as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=2)
        fh.write('\n')
    os.replace(tmp, STATE)


def _strip(text):
    return re.sub(r'[<>:"/\\|?*]', '_', text)


def backup_save_once_per_day():
    if not os.path.isfile(SAVE):
        return None
    today = time.strftime('%Y%m%d')
    dst = os.path.join(BACKUP_DIR, '%s-my-team.sqlite3.bak' % today)
    if not os.path.exists(dst):
        dst = str(save_backup.snapshot(SAVE, BACKUP_DIR,
                                       '{stamp}-my-team.sqlite3.bak', stamp=today))
    save_backup.prune(BACKUP_DIR, '*-my-team.sqlite3.bak')
    return dst


def restore_save_if_missing():
    if os.path.isfile(SAVE) or not os.path.isdir(BACKUP_DIR):
        return None
    cands = sorted(n for n in os.listdir(BACKUP_DIR) if n.endswith('my-team.sqlite3.bak'))
    if not cands:
        return None
    src = os.path.join(BACKUP_DIR, cands[-1])
    for suf in ('', '-wal', '-shm'):
        if os.path.isfile(src + suf):
            shutil.copy2(src + suf, SAVE + suf)
    return src


def list_backups():
    if not os.path.isdir(BACKUP_DIR):
        return []
    return [os.path.join(BACKUP_DIR, n) for n in sorted(os.listdir(BACKUP_DIR))
            if n.endswith('.cpk.bak')]


def _trim_backups(keep=20):
    for old in list_backups()[:-keep]:
        try:
            os.remove(old)
        except OSError:
            pass


# ---------------------------------------------------------------- 主流程

def status():
    name = live_name()
    path = live_path(name)
    cur = sha256(path) if os.path.isfile(path) else None
    comps = load_components()
    digest = components_digest(comps)
    st = read_state()
    lp = _live_publish()
    dl = os.path.join(ROOT, 'game', 'ProgramData', 'KONAMI', 'eFootball', 'ST', 'Download', name)
    try:
        rel_dir = lp._release_dir(name)
    except Exception:
        rel_dir = None
    rel = os.path.join(rel_dir, name) if rel_dir else None
    copies = {
        'download': sha256(dl) if os.path.isfile(dl) else None,
        'release': sha256(rel) if rel and os.path.isfile(rel) else None,
        'recorded': lp.current_recorded(),
    }
    copies['consistent'] = bool(cur) and all(v == cur for v in copies.values() if v)
    bmeta = base_meta(name)
    return {
        'live_cpk': name,
        'path': _root_relative(path),
        'sha256': cur,
        'recorded': copies['recorded'],
        'copies': copies,
        'base': bmeta,
        'base_ready': bool(bmeta.get('sha256')),
        'state': st,
        'components_digest': digest,
        'components': [{'id': c['id'], 'title': c.get('title') or '',
                        'kind': c.get('kind') or 'cpk-native',
                        'version': c.get('version', 1),
                        'enabled': c.get('enabled', True)} for c in comps],
        'up_to_date': bool(cur and st.get('live_cpk') == name
                           and st.get('applied_sha256') == cur
                           and st.get('components_digest') == digest),
        'game_running': game_running(),
        'backups': [_root_relative(p) for p in list_backups()],
    }


def verify_edits(raw, edits):
    """检查 raw 里是否真的已经带上了这些改动；返回缺失/不符的列表。"""
    nc = _nc()
    cpk = nc.Cpk(raw)
    bad = []
    if edits.get('booster'):
        blob = nc.unwrap(cpk.read(BOOSTER))
        found = {}
        for i in range(0, len(blob) - 3, 4):
            v = int.from_bytes(blob[i:i + 4], 'little')
            found.setdefault(v & 0x3FF, v)
        for item in edits['booster']:
            cid = int(item['id']) & 0x3FF
            want = (cid | ((int(item.get('amount', 0)) & 31) << 10)
                    | ((int(item.get('attr', 0)) & 31) << 15))
            if found.get(cid) != want:
                bad.append('增能 %d' % cid)
    if edits.get('link'):
        blob = nc.unwrap(cpk.read(LINK))
        found = {}
        for i in range(0, len(blob), 8):
            rec = bytes(blob[i:i + 8])
            found.setdefault(rec[0] | ((rec[1] & 3) << 8), rec)
        for item in edits['link']:
            cid = int(item['id']) & 0x3FF
            if found.get(cid, b'').hex() != str(item['record']).lower():
                bad.append('联动 %d' % cid)
    return bad


def apply(name=None, dry_run=False, force=False, backup_save=True, rebuild=False):
    name = name or live_name()
    path = live_path(name)
    if not os.path.isfile(path):
        raise RuntimeError('找不到 live 包：%s' % path)

    comps = load_components()
    edits = merge_edits(comps)
    digest = components_digest(comps)
    st = read_state()

    with open(path, 'rb') as fh:
        raw = fh.read()
    cur = hashlib.sha256(raw).hexdigest()

    if rebuild:
        base = read_base(name)
        if base is None:
            raise RuntimeError('还没有基线快照（_data\\local-mods\\base\\%s），无法 --rebuild' % name)
        raw = base
        cur = hashlib.sha256(raw).hexdigest()

    if not force and not rebuild and st.get('live_cpk') == name \
            and st.get('applied_sha256') == cur and st.get('components_digest') == digest \
            and not verify_edits(raw, edits):
        return {'status': 'up-to-date', 'live_cpk': name, 'sha256': cur,
                'recorded': _live_publish().current_recorded(), 'changes': [],
                'components': digest}

    out, msgs = build(raw, edits)
    target = hashlib.sha256(out).hexdigest()

    if dry_run:
        return {'status': 'dry-run', 'live_cpk': name, 'sha256': cur,
                'target_sha256': target, 'recorded': _live_publish().current_recorded(),
                'changes': msgs, 'bytes_changed': out != raw, 'components': digest}

    if game_running():
        raise RuntimeError('游戏/网关还在运行（8086 占用或 eFootball.exe 未退），先完全退出')

    restored = restore_save_if_missing()
    saved = backup_save_once_per_day() if backup_save else None

    lp = _live_publish()
    preview = lp.publish(dry_run=True, name=name)
    dl = os.path.join(ROOT, 'game', 'ProgramData', 'KONAMI', 'eFootball', 'ST', 'Download', name)
    rel = os.path.join(preview['release_dir'], name)
    copies_ok = (preview['old'] == cur
                 and os.path.isfile(dl) and sha256(dl) == cur
                 and os.path.isfile(rel) and sha256(rel) == cur)

    if out == raw and copies_ok and not rebuild and not verify_edits(raw, edits):
        write_state({
            'live_cpk': name, 'applied_sha256': cur, 'source_sha256': cur,
            'components_digest': digest, 'components': [c['id'] for c in comps if c.get('enabled', True)],
            'applied_at': time.strftime('%Y-%m-%dT%H:%M:%S'),
            'cpk_backup': None, 'changes': msgs,
            'save_backup': _root_relative(saved) if saved else None,
            'save_restored_from': _root_relative(restored) if restored else None,
        })
        return {'status': 'up-to-date', 'live_cpk': name, 'sha256': cur,
                'recorded': preview['old'], 'changes': msgs, 'components': digest}

    # 真正要写盘：把「作者原版」留成基线。
    # 只有当前文件不是我们上次输出的那份（= 作者更新或外来改动）才需要重记基线。
    base_note = None
    if not rebuild:
        old_base = base_meta(name)
        last_applied = (st.get('applied_sha256') or '')
        if not old_base.get('sha256') or (cur != last_applied):
            capture_base(name, raw)
            base_note = 'captured' if not old_base else 'updated'

    bak = None
    if out != raw:
        os.makedirs(BACKUP_DIR, exist_ok=True)
        stamp = time.strftime('%Y%m%d-%H%M%S')
        bak = os.path.join(BACKUP_DIR, '%s-%s.bak' % (stamp, _strip(name)))
        shutil.copy2(path, bak)
        _trim_backups()
        tmp = path + '.reapply.new'
        with open(tmp, 'wb') as fh:
            fh.write(out)
        os.replace(tmp, path)

    info = lp.publish(name=name)

    new = sha256(path)
    problems = []
    if info.get('new') != new:
        problems.append('publish 报告的哈希与盘上不一致')
    if info.get('download_sha') and info['download_sha'] != new:
        problems.append('Download 副本不一致')
    if info.get('release_sha') and info['release_sha'] != new:
        problems.append('release 目录副本不一致')
    if lp.current_recorded() != new:
        problems.append('pc-installed.json 登记没跟上')
    if problems:
        raise RuntimeError('发布后校验失败：' + '；'.join(problems))

    write_state({
        'live_cpk': name, 'applied_sha256': new, 'source_sha256': cur,
        'components_digest': digest,
        'components': [c['id'] for c in comps if c.get('enabled', True)],
        'applied_at': time.strftime('%Y-%m-%dT%H:%M:%S'),
        'cpk_backup': _root_relative(bak) if bak else None,
        'base_note': base_note,
        'save_backup': _root_relative(saved) if saved else None,
        'save_restored_from': _root_relative(restored) if restored else None,
        'changes': msgs,
    })
    return {'status': 'applied', 'live_cpk': name, 'sha256': new, 'previous': cur,
            'changes': msgs, 'components': digest,
            'backup': _root_relative(bak) if bak else None,
            'base_note': base_note,
            'save_backup': _root_relative(saved) if saved else None,
            'save_restored_from': _root_relative(restored) if restored else None}


def restore(backup=None, name=None):
    """把某个包备份写回 live 包并同步登记（改坏了退回上一版）。"""
    name = name or live_name()
    path = live_path(name)
    files = list_backups()
    if backup:
        if not os.path.isfile(backup):
            raise RuntimeError('备份不存在：%s' % backup)
        src = backup
    elif files:
        src = files[-1]
    else:
        base = read_base(name)
        if base is None:
            raise RuntimeError('没有包备份，也没有基线快照')
        src = capture_base(name, base)

    if game_running():
        raise RuntimeError('游戏/网关还在运行，先完全退出再恢复')

    os.makedirs(BACKUP_DIR, exist_ok=True)
    stamp = time.strftime('%Y%m%d-%H%M%S')
    cur_bak = os.path.join(BACKUP_DIR, '%s-pre-restore-%s.bak' % (stamp, _strip(name)))
    if os.path.isfile(path):
        shutil.copy2(path, cur_bak)

    tmp = path + '.restore.new'
    shutil.copyfile(src, tmp)
    os.replace(tmp, path)

    lp = _live_publish()
    info = lp.publish(name=name)
    new = sha256(path)
    problems = []
    if info.get('new') != new:
        problems.append('publish 哈希不一致')
    if info.get('download_sha') != new:
        problems.append('Download 副本不一致')
    if info.get('release_sha') != new:
        problems.append('release 副本不一致')
    if lp.current_recorded() != new:
        problems.append('登记没跟上')
    if problems:
        raise RuntimeError('恢复后校验失败：' + '；'.join(problems))

    comps = load_components()
    write_state({
        'live_cpk': name, 'applied_sha256': new,
        # 故意不写 components_digest：恢复只是一次性的，
        # 下次启动仍会按组件把改动重新放上去（想长期停用就设 enabled=false 再 --rebuild）
        'components_digest': '',
        'applied_at': time.strftime('%Y-%m-%dT%H:%M:%S'),
        'restored_from': _root_relative(src),
        'cpk_backup': _root_relative(cur_bak),
        'changes': ['恢复到 %s' % _root_relative(src)],
    })
    return {'status': 'restored', 'live_cpk': name, 'sha256': new,
            'from': _root_relative(src),
            'previous_backed_up': _root_relative(cur_bak)}


# ---------------------------------------------------------------- 分发

def export_component(cid, out_dir=None):
    """把单个组件打成可分发 zip：组件 json + runner + 安装.cmd。"""
    comp = find_component(cid)
    out_dir = out_dir or os.path.join(DATA_ROOT, 'data', 'dist')
    os.makedirs(out_dir, exist_ok=True)
    ver = int(comp.get('version', 1))
    zip_path = os.path.join(out_dir, '%s-v%d.zip' % (cid, ver))
    os.makedirs(STATE_DIR, exist_ok=True)
    stage = os.path.join(STATE_DIR, '.stage-%s-%d' % (_strip(cid), os.getpid()))
    shutil.rmtree(stage, ignore_errors=True)
    app = os.path.join(stage, 'app')
    os.makedirs(app)

    with open(os.path.join(stage, 'component.json'), 'w', encoding='utf-8', newline='\n') as fh:
        doc = {k: v for k, v in comp.items() if not k.startswith('_')}
        json.dump(doc, fh, ensure_ascii=False, indent=2)
        fh.write('\n')

    for src in (os.path.join(HERE, 'local_mods.py'), os.path.join(HERE, 'reapply.py'),
                os.path.join(HERE, 'live_publish.py')):
        if os.path.isfile(src):
            shutil.copy2(src, os.path.join(app, os.path.basename(src)))

    install_cmd = (
        '@echo off\r\n'
        'setlocal\r\n'
        'set PYTHONDONTWRITEBYTECODE=1\r\n'
        'cd /d "%~dp0"\r\n'
        'if not exist "..\\..\\python\\python.exe" (\r\n'
        '  echo [错误] 请把这个文件夹解压到游戏的 work\\ 目录下（例如 work\\_mods\\）再运行。\r\n'
        '  pause\r\n'
        '  exit /b 1\r\n'
        ')\r\n'
        '"%~dp0..\\..\\python\\python.exe" -B "%~dp0app\\reapply.py" --install "%~dp0component.json"\r\n'
        'if errorlevel 1 (\r\n'
        '  echo.\r\n'
        '  echo [失败] 组件没装上，看上面的提示。\r\n'
        ')\r\n'
        'pause\r\n'
    )
    with open(os.path.join(stage, '安装.cmd'), 'wb') as fh:
        fh.write(install_cmd.encode('gbk'))

    readme = ''.join([
        '组件：%s\n' % (comp.get('title') or cid),
        '版本：v%d\n' % ver,
        '类型：%s\n' % (comp.get('kind') or 'cpk-native'),
        '\n安装：把本文件夹解压到游戏的 work\\ 下（例如 work\\_mods\\%s-v%d\\），\n' % (cid, ver),
        '然后双击 安装.cmd。脚本会：\n',
        '  1) 把 component.json 放进 work\\ef27-local-mods\\components\\；\n',
        '  2) 立即把改动重放到当前 live cpk 并同步哈希登记；\n',
        '  3) 以后每次用「启动养成版-自动应用改动.cmd」启动都会自动维护。\n',
        '\n要求：游戏和网关已完全退出；安装前脚本会自动备份原包与存档。\n',
        '卸载：删掉 work\\ef27-local-mods\\components\\%s.json，再跑\n' % cid,
        '  python -B work\\ef27-local-mods\\reapply.py --rebuild\n',
    ])
    with open(os.path.join(stage, '说明.txt'), 'w', encoding='utf-8', newline='\n') as fh:
        fh.write(readme)

    root_name = '%s-v%d' % (cid, ver)
    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zf:
        for dirpath, _dirs, files in os.walk(stage):
            for fn in files:
                full = os.path.join(dirpath, fn)
                arc = os.path.join(root_name, os.path.relpath(full, stage))
                zf.write(full, arc)
    shutil.rmtree(stage, ignore_errors=True)
    return zip_path


def install_component(json_path):
    """把一个组件 json 装进 components\\ 并立刻应用。"""
    if not os.path.isfile(json_path):
        raise RuntimeError('找不到组件文件：%s' % json_path)
    with open(json_path, encoding='utf-8') as fh:
        doc = json.load(fh)
    if doc.get('format') != 'ef27-cpk-component-v1':
        raise RuntimeError('不是 ef27-cpk-component-v1 组件')
    if not doc.get('id'):
        raise RuntimeError('组件缺少 id')
    os.makedirs(COMPONENTS_DIR, exist_ok=True)
    dst = os.path.join(COMPONENTS_DIR, '%s.json' % doc['id'])
    shutil.copy2(json_path, dst)
    res = apply()
    res['installed_to'] = _root_relative(dst)
    return res
