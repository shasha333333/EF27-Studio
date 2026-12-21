# -*- coding: utf-8 -*-
"""教练修改器 · 数据层（存档 + cpk 表 + 组件）。

- 存档：`data\\gateway\\my-team.sqlite3` 的 `coaches` 表（coach_id, serial, json）
  `json.ability_id` = [增能1, 增能2, Link1, Link2]；战术 6 个 0~99 字段。
- cpk 表：当前 live 包（`local_mods.live_name()`）里的
  `common/etc/pesdb/CoachLink.bin`（8 B/条）与 `CoachBooster.bin`（4 B/条）。
- 新增联动/增能：写成 `work\\ef27-local-mods\\components\\*.json` 再交给 `local_mods.apply()`，
  这样作者更新覆盖 live 包后仍会被重放回来。
"""
import json
import os
import shutil
import socket
import sqlite3
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.dirname(HERE)          # coach-editor 工具目录
REPO = os.path.dirname(os.path.dirname(os.path.dirname(TOOL)))   # EF27-Studio（开发树）
ROOT_LEVELS = 6                       # 往上最多找 6 层（含自己 7 个位置）
ROOT_HINT = os.path.join(HERE, 'root-path.txt')


def _looks_like_root(path):
    """以存档为唯一判据（跟加卡器一致）。"""
    try:
        return os.path.isfile(os.path.join(path, 'data', 'gateway', 'my-team.sqlite3'))
    except OSError:
        return False


def _find_root(start, levels=ROOT_LEVELS):
    """从 start 往上找 data\\gateway\\my-team.sqlite3，最多 levels 层；找不到返回 None。"""
    d = os.path.abspath(start)
    for _ in range(levels + 1):
        if _looks_like_root(d):
            return d
        parent = os.path.dirname(d)
        if parent == d:
            break
        d = parent
    return None


def _ask_root():
    """找不到存档时弹窗让用户选游戏根目录；选了记进 root-path.txt。取消返回 None。"""
    try:
        import tkinter
        from tkinter import filedialog, messagebox
    except Exception:                 # noqa: BLE001
        return None
    win = None
    try:
        win = tkinter.Tk()
        win.withdraw()
        win.attributes('-topmost', True)
        messagebox.showinfo(
            '教练修改器需要养成版目录',
            '附近 6 层内没找到存档 data\\gateway\\my-team.sqlite3。\n'
            '请选择养成版根目录（里面应有 data 和 python 两个文件夹）。')
        for _ in range(3):
            picked = filedialog.askdirectory(title='选择养成版根目录（含 data\\gateway 与 python）')
            if not picked:
                return None
            if _looks_like_root(picked):
                return os.path.abspath(picked)
            messagebox.showwarning('教练修改器',
                                   '这个目录里没有 data\\gateway\\my-team.sqlite3，请再选一次。')
    except Exception:                 # noqa: BLE001
        return None
    finally:
        try:
            if win is not None:
                win.destroy()
        except Exception:             # noqa: BLE001
            pass
    return None


def pick_root():
    """游戏根目录：环境变量 → root-path.txt → 6 层内自动找 → 弹窗选 → 兜底往上三层。

    跟加卡器同一套逻辑：`root-path.txt` 就放在 app\\ 里（发行包里是 `app\\root-path.txt`），
    `--selftest` / `--smoke` 这类静默跑法不弹窗。
    """
    for env_name in ('EF27_COACH_EDITOR_ROOT', 'EF27_GAME_ROOT'):
        env = os.environ.get(env_name, '').strip().strip('"')
        if env and _looks_like_root(env):
            return os.path.abspath(env)
    try:
        with open(ROOT_HINT, encoding='utf-8', errors='ignore') as fh:
            raw = fh.read().strip().strip('"')
    except OSError:
        raw = ''
    if raw and _looks_like_root(raw):
        return os.path.abspath(raw)
    found = _find_root(HERE)
    if found:
        return found
    quiet = any(a in ('--version', '-V', '--help', '-h', '--selftest', '--smoke')
                for a in sys.argv[1:])
    if not quiet:
        picked = _ask_root()
        if picked:
            try:
                with open(ROOT_HINT, 'w', encoding='utf-8') as fh:
                    fh.write(picked)
            except OSError:
                pass
            return picked
    return os.path.abspath(os.path.join(HERE, '..', '..', '..'))


ROOT = pick_root()
# 让 vendor 进来的 local_mods / live_publish / coach_link_edit 用同一个根
if not os.environ.get('EF27_GAME_ROOT') or not _looks_like_root(os.environ['EF27_GAME_ROOT']):
    os.environ['EF27_GAME_ROOT'] = ROOT
VENDOR = os.path.join(HERE, 'vendor')
for _p in (VENDOR, os.path.join(ROOT, 'runtime'),
           os.path.join(REPO, 'src', 'shared', 'base', 'libs')):
    if os.path.isdir(_p) and _p not in sys.path:
        sys.path.insert(0, _p)
if os.path.isdir(VENDOR) and VENDOR in sys.path:
    sys.path.remove(VENDOR)
    sys.path.insert(0, VENDOR)

import native_cpk as nc          # noqa: E402
import coach_link_edit as cle    # noqa: E402
import local_mods as lm          # noqa: E402
import save_backup               # noqa: E402

SAVE = os.path.join(ROOT, 'data', 'gateway', 'my-team.sqlite3')
BACKUP_DIR = os.path.join(REPO, 'data', 'backups', 'coach-editor')
CACHE_DIR = os.path.join(TOOL, '_data', 'cache')
STUDIO = os.path.join(ROOT, 'studio')
PESDB = 'common/etc/pesdb/'
LINK = PESDB + 'CoachLink.bin'
BOOSTER = PESDB + 'CoachBooster.bin'

TACTICS = (
    ('possession', '控球游戏'),
    ('short_counter', '快速反击'),
    ('long_counter', '长传反击'),
    ('side_attack', '外侧'),
    ('long_ball', '长传球'),
    ('overload', '过载（overload）'),
)
SLOT_NAMES = ('增能 1', '增能 2', 'Link 1', 'Link 2')

# 联动效果编号 → 文案（与游戏文本表一致，来自原版修改器）
LINK_EFFECTS = {
    0: '过顶长传',
    1: '斜长传',
    2: '积极调整',
    3: '突破传球',
    4: '二过一配合',
    5: '暗影联动',
    6: '双人逼抢',
}


def tactics_rows():
    """[(序号, 字段名, 中文)]，序号从 0 开始，方便和游戏/存档对照。"""
    return [(i, field, label) for i, (field, label) in enumerate(TACTICS)]


# ---------------------------------------------------------------- 资源

_cache = {}


def clear_cache():
    _cache.clear()


def _json(path, key):
    with open(path, encoding='utf-8') as fh:
        return json.load(fh).get(key) or []


def styles():
    """{id: {label, english, description}}"""
    if 'styles' not in _cache:
        rows = _json(os.path.join(STUDIO, 'pc-resources', 'native-playing-styles.json'), 'rows')
        _cache['styles'] = {int(r['id']): r for r in rows}
    return _cache['styles']


def attributes():
    """{coach_enum: label}"""
    if 'attrs' not in _cache:
        rows = _json(os.path.join(STUDIO, 'resources', 'native-coach-attributes.json'), 'rows')
        _cache['attrs'] = {int(r['coach_enum']): (r.get('label') or str(r['coach_enum'])) for r in rows}
    return _cache['attrs']


def link_templates():
    """{template_id: template}（只有原生 1..32 有名字/说明/效果）"""
    if 'templates' not in _cache:
        rows = _json(os.path.join(STUDIO, 'pc-resources', 'native-coach-links.json'), 'templates')
        _cache['templates'] = {int(r['template_id']): r for r in rows}
    return _cache['templates']


def style_label(sid):
    row = styles().get(int(sid))
    return (row.get('label') or row.get('english') or str(sid)) if row else ('风格 %s' % sid)


def attribute_label(eid):
    return attributes().get(int(eid), '属性 %s' % eid)


# ---------------------------------------------------------------- cpk 表

def _live_raw(table):
    key = ('raw', table, lm.live_path())
    path = lm.live_path()
    stamp = os.path.getmtime(path)
    if _cache.get('stamp') != stamp:
        _cache.clear()
        _cache['stamp'] = stamp
    if key not in _cache:
        with open(path, 'rb') as fh:
            cpk = nc.Cpk(fh.read())
        _cache[key] = nc.unwrap(cpk.read(table))
    return _cache[key]


def _template_rows():
    rows = []
    for tid, tpl in link_templates().items():
        label = tpl.get('label') or ''
        if not label or label.lower().startswith('dummy'):
            continue                       # 原生表里的占位条目，不参与推断
        rows.append({
            'id': int(tid),
            'label': label,
            'effect': int(tpl.get('effect', -1)),
            'src': tpl.get('source_style'),
            'tgt': tpl.get('target_style'),
            'src_pos': set(tpl.get('source_positions') or []),
            'tgt_pos': set(tpl.get('target_positions') or []),
        })
    return rows


def infer_effect(info):
    """按 核心风格 / 关键风格 / 位置 找最像的原生模板，返回「效果（同类 X）」。

    原生文本表只有 1..32；作者追加的联动（445/489/…/1004 以及自定义 id）
    风格对常常不在模板里，这时按下列权重找最近的模板：
      核心风格相同 +4、关键风格相同 +4，两侧位置每重合一个 +2。
    至少命中一侧风格才算数（否则返回 None）。
    """
    best = None
    src_pos = set(info.get('src_pos') or [])
    tgt_pos = set(info.get('tgt_pos') or [])
    for t in _template_rows():
        score = 0
        if info.get('src_style') == t['src']:
            score += 4
        if info.get('tgt_style') == t['tgt']:
            score += 4
        score += 2 * len(src_pos & t['src_pos'])
        score += 2 * len(tgt_pos & t['tgt_pos'])
        if score < 4:
            continue
        if best is None or (score, -t['id']) > best[0]:
            best = ((score, -t['id']), t)
    if not best:
        return None
    t = best[1]
    text = LINK_EFFECTS.get(t['effect'], '')
    if not text:
        return None
    return '%s（同类 %s）' % (text, t['label'])


def links():
    """{id: {record, src_style, src_pos, tgt_style, tgt_pos, condition, name, effect}}"""
    raw = _live_raw(LINK)
    templates = link_templates()
    out = {}
    for i in range(0, len(raw) - 7, 8):
        rec = raw[i:i + 8]
        lid = rec[0] | ((rec[1] & 3) << 8)
        d = cle.decode(rec, styles())
        info = {
            'id': lid,
            'record': rec.hex(),
            'src_style': d['src_style'],
            'src_pos': sorted(d['src_pos']),
            'tgt_style': d['tgt_style'],
            'tgt_pos': sorted(d['tgt_pos']),
            'condition': d['condition'],
            'name': '联动 %s' % lid,
            'effect': '',
        }
        tpl = templates.get(lid)
        if tpl:
            label = tpl.get('label') or ''
            info['name'] = label if label and not label.lower().startswith('dummy') \
                else '联动 %s' % lid
            info['effect'] = LINK_EFFECTS.get(int(tpl.get('effect', -1)), '')
            info['description'] = tpl.get('description') or ''
        else:
            info['description'] = ''
            inferred = infer_effect(info)
            if inferred:
                info['effect'] = inferred
        out[lid] = info
    return out


def boosters():
    """{id: {amount, attribute}}"""
    raw = _live_raw(BOOSTER)
    out = {}
    for i in range(0, len(raw) - 3, 4):
        v = int.from_bytes(raw[i:i + 4], 'little')
        bid = v & 0x3FF
        out[bid] = {'id': bid, 'amount': (v >> 10) & 31, 'attribute': (v >> 15) & 31}
    return out


def link_position_text(positions):
    return '、'.join(cle.POS[p] for p in sorted(positions)) if positions else '不限'


def style_positions(style_id):
    """该风格在游戏里可踢的位置（id 集合，按 native-playing-styles.json 的 positions）。"""
    row = styles().get(int(style_id)) or {}
    out = set()
    for name in row.get('positions') or []:
        try:
            out.add(cle.POS_NAMES.index(name))
        except ValueError:
            pass
    return out


def position_choices(style_id):
    """该风格在游戏里可选的「位置组」：[(frozenset(ids), 显示文本)]。

    位置组用 coach_link_edit.GROUPS（CB / LB+RB / DMF / CMF / LMF+RMF / AMF / LWF+RWF / SS / CF），
    只保留风格允许的那些。没有「不限」：守门员这类没有位置位的风格固定显示 GK
    （编码上等于不写位置位，和游戏里 GK 联动一致）。
    """
    allowed = style_positions(style_id)
    out = []
    for group in cle.GROUPS:
        if set(group) <= allowed:
            out.append((frozenset(group), '、'.join(cle.POS[p] for p in sorted(group))))
    if not out:
        row = styles().get(int(style_id)) or {}
        if 'GK' in (row.get('positions') or []) or not allowed:
            out.append((frozenset(), 'GK'))
    return out


def position_choice_index(style_id, positions):
    """把一组位置映射回 position_choices 的下标；映射不上返回 None。"""
    want = frozenset(int(p) for p in positions)
    for idx, (group, _label) in enumerate(position_choices(style_id)):
        if group == want:
            return idx
    return None


def link_summary(info):
    return '核心 %s · %s  →  关键 %s · %s%s' % (
        style_label(info['src_style']), link_position_text(info['src_pos']),
        style_label(info['tgt_style']), link_position_text(info['tgt_pos']),
        '（双人）' if info.get('condition') else '')


def booster_summary(info):
    return '+%d %s（编号 %d）' % (info['amount'], attribute_label(info['attribute']), info['id'])


def link_choice_text(info):
    return '%s · %s' % (info['name'], link_summary(info))


def link_text(info):
    lines = [
        '名称：%s' % info['name'],
        '触发：核心 %s  →  关键 %s' % (
            '%s · %s' % (style_label(info['src_style']), link_position_text(info['src_pos'])),
            '%s · %s' % (style_label(info['tgt_style']), link_position_text(info['tgt_pos']))),
        '效果：%s' % (info['effect'] or '未知（不在原生文本表里）'),
    ]
    if info.get('description'):
        lines.append('说明：%s' % info['description'])
    if info.get('condition'):
        lines.append('（双人联动）')
    return '\n'.join(lines)


def booster_choice_text(info):
    return '%s' % booster_summary(info)


# ---------------------------------------------------------------- 存档

def game_running():
    try:
        with socket.create_connection(('127.0.0.1', 8086), 0.3):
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


def _snapshot():
    """写盘前快照（含 -wal/-shm）；按统一配置保留初始 N 份 + 最新 N 份。"""
    return save_backup.backup(SAVE, BACKUP_DIR, 'my-team-{stamp}.sqlite3',
                              glob_pattern='my-team-*.sqlite3')


def _save_copy():
    """WAL 库直接读会碰 -shm 锁；复制一份再读，避免和游戏/网关抢锁。"""
    os.makedirs(CACHE_DIR, exist_ok=True)
    dst = os.path.join(CACHE_DIR, 'read.sqlite3')
    shutil.copy2(SAVE, dst)
    for suf in ('-wal', '-shm'):
        src = SAVE + suf
        if os.path.isfile(src):
            shutil.copy2(src, dst + suf)
        elif os.path.isfile(dst + suf):
            try:
                os.remove(dst + suf)
            except OSError:
                pass
    return dst


def coaches():
    """[{key, coach_id, serial, name, ability_id, tactics}]"""
    con = sqlite3.connect(_save_copy())
    try:
        rows = con.execute('SELECT coach_id, serial, json FROM coaches').fetchall()
    finally:
        con.close()
    out = []
    for cid, serial, blob in rows:
        doc = json.loads(blob)
        out.append({
            'key': (cid, serial),
            'coach_id': cid,
            'serial': serial,
            'name': doc.get('name') or doc.get('name_en') or str(cid),
            'name_en': doc.get('name_en') or '',
            'ability_id': list(doc.get('ability_id') or [0, 0, 0, 0]),
            'tactics': {k: doc.get(k) for k, _ in TACTICS},
        })
    out.sort(key=lambda r: (r['name'], r['coach_id']))
    return out


def _update_coach(key, mutate, tag):
    if game_running():
        raise RuntimeError('游戏/网关还在运行（8086 或 eFootball.exe），先完全退出')
    backup = _snapshot()
    con = sqlite3.connect(SAVE)
    try:
        with con:
            row = con.execute('SELECT json FROM coaches WHERE coach_id=? AND serial=?', key).fetchone()
            if row is None:
                raise RuntimeError('存档里找不到教练 %s' % (key,))
            doc = json.loads(row[0])
            mutate(doc)
            text = json.dumps(doc, ensure_ascii=False)
            con.execute('UPDATE coaches SET json=? WHERE coach_id=? AND serial=?', (text, *key))
            back = json.loads(con.execute('SELECT json FROM coaches WHERE coach_id=? AND serial=?',
                                          key).fetchone()[0])
        return back, backup
    finally:
        con.close()


def set_slots(key, changes):
    """批量更新 ability_id 指定槽位；changes 是 {槽位下标: 编号}。"""
    if not changes:
        raise RuntimeError('没有要写入的槽位')
    updates = {int(slot): int(value) for slot, value in changes.items()}
    if any(slot < 0 for slot in updates):
        raise RuntimeError('槽位下标不能小于 0')

    def mutate(doc):
        ids = list(doc.get('ability_id') or [0, 0, 0, 0])
        if len(ids) < 4:
            raise RuntimeError('这名教练的 ability_id 少于 4 位')
        invalid = [slot for slot in updates if slot >= len(ids)]
        if invalid:
            raise RuntimeError('槽位下标超出 ability_id 范围：%s' % ', '.join(map(str, invalid)))
        for slot, value in updates.items():
            ids[slot] = value
        doc['ability_id'] = ids
    return _update_coach(key, mutate, 'slot')


def set_slot(key, slot, value):
    """兼容单槽更新；slot: 0/1 = 增能 1/2，2/3 = Link 1/2。"""
    return set_slots(key, {slot: value})


def set_tactics(key, changes):
    bad = [k for k, v in changes.items() if k not in dict(TACTICS) or not isinstance(v, int) or not 0 <= v <= 99]
    if bad:
        raise RuntimeError('战术数值必须是 0~99 的整数：%s' % ', '.join(bad))

    def mutate(doc):
        doc.update({k: int(v) for k, v in changes.items()})
    return _update_coach(key, mutate, 'tactics')


# ---------------------------------------------------------------- 新增定义（组件）

def next_free_id(existing, start=1004):
    """从 start 往上找第一个没占用的编号（上限 1023）。"""
    used = set(int(i) for i in existing)
    cid = max(1, min(int(start), 1023))
    while cid <= 1023 and cid in used:
        cid += 1
    if cid > 1023:
        raise RuntimeError('1004..1023 都占用了，手工指定一个空号')
    return cid


def _write_component(doc):
    os.makedirs(lm.COMPONENTS_DIR, exist_ok=True)
    path = os.path.join(lm.COMPONENTS_DIR, '%s.json' % doc['id'])
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8', newline='\n') as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=2)
        fh.write('\n')
    os.replace(tmp, path)
    return path


def _component_files():
    if not os.path.isdir(lm.COMPONENTS_DIR):
        return []
    return sorted(os.path.join(lm.COMPONENTS_DIR, n) for n in os.listdir(lm.COMPONENTS_DIR)
                  if n.endswith('.json'))


def _write_json(path, doc):
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8', newline='\n') as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=2)
        fh.write('\n')
    os.replace(tmp, path)


def detach(kind, cid):
    """把某个 id 从已有组件里摘出去，避免「同一 id 两个组件给不同值」的冲突。

    改已有条目（原生或作者追加）时先摘，再写自己的同名组件。
    组件被摘空就删文件。
    """
    for path in _component_files():
        try:
            with open(path, encoding='utf-8') as fh:
                doc = json.load(fh)
        except (OSError, ValueError):
            continue
        if doc.get('format') != 'ef27-cpk-component-v1':
            continue
        if (doc.get('kind') or 'cpk-native') != 'cpk-native':
            continue
        edits = doc.get('edits') or {}
        items = edits.get(kind) or []
        kept = [it for it in items if int(it.get('id', -1)) != int(cid)]
        if len(kept) == len(items):
            continue
        other = 'link' if kind == 'booster' else 'booster'
        if kept or (edits.get(other) or []):
            if kept:
                edits[kind] = kept
            else:
                edits.pop(kind, None)
            doc['edits'] = edits
            _write_json(path, doc)
        else:
            try:
                os.remove(path)
            except OSError:
                pass


def managed_ids(kind):
    """当前组件里我们自己管着的 id 集合（增能 / 联动 分开算）。"""
    out = set()
    for path in _component_files():
        try:
            with open(path, encoding='utf-8') as fh:
                doc = json.load(fh)
        except (OSError, ValueError):
            continue
        if (doc.get('kind') or 'cpk-native') != 'cpk-native':
            continue
        for item in (doc.get('edits') or {}).get(kind) or []:
            try:
                out.add(int(item['id']))
            except (KeyError, TypeError, ValueError):
                pass
    return out


def create_link(link_id, src_style, src_pos, tgt_style, tgt_pos, condition=False, note='',
                remember=True):
    rec = cle.build_record(int(link_id), int(src_style), set(src_pos), int(tgt_style),
                           set(tgt_pos), bool(condition))
    info = {'id': int(link_id), 'src_style': int(src_style), 'src_pos': sorted(src_pos),
            'tgt_style': int(tgt_style), 'tgt_pos': sorted(tgt_pos), 'condition': bool(condition)}
    desc = link_summary(info)
    comp = {
        'format': 'ef27-cpk-component-v1',
        'id': 'custom-link-%d' % link_id,
        'title': '自定义联动 %d（%s）' % (link_id, desc),
        'kind': 'cpk-native',
        'version': 1,
        'enabled': True,
        'order': 120,
        'tables': [LINK],
        'edits': {'link': [{'id': int(link_id), 'record': rec.hex(),
                            'note': (note or desc)}]},
        'dist': {'shareable': True, 'note': '游戏内名称/描述为空，功能正常。'},
    }
    detach('link', int(link_id))
    path = _write_component(comp)
    res = lm.apply()
    if remember:
        save_settings(last_link_id=int(link_id))
    return {'component': path, 'apply': res, 'record': rec.hex(), 'summary': desc,
            'id': int(link_id)}


def update_link(link_id, src_style, src_pos, tgt_style, tgt_pos, condition=False):
    """改已有联动（原生/作者追加/自定义）：写同名组件覆盖，不动「上次新增」游标。"""
    return create_link(link_id, src_style, src_pos, tgt_style, tgt_pos, condition,
                       note='修改已有联动', remember=False)


def create_booster(booster_id, amount, attribute, note='', remember=True):
    amount = int(amount)
    attribute = int(attribute)
    if not 1 <= amount <= 31:
        raise RuntimeError('加成量必须在 1~31')
    if not 1 <= attribute <= 31:
        raise RuntimeError('属性编号必须在 1~31')
    bid = int(booster_id)
    v = (bid & 0x3FF) | ((amount & 31) << 10) | ((attribute & 31) << 15)
    comp = {
        'format': 'ef27-cpk-component-v1',
        'id': 'custom-booster-%d' % bid,
        'title': '自定义增能 %d（+%d %s）' % (bid, amount, attribute_label(attribute)),
        'kind': 'cpk-native',
        'version': 1,
        'enabled': True,
        'order': 110,
        'tables': [BOOSTER],
        'edits': {'booster': [{'id': bid, 'amount': amount, 'attr': attribute}]},
        'dist': {'shareable': True, 'note': note or '自定义增能条目。'},
    }
    detach('booster', bid)
    path = _write_component(comp)
    res = lm.apply()
    if remember:
        save_settings(last_booster_id=bid)
    return {'component': path, 'apply': res,
            'summary': '+%d %s（编号 %d）' % (amount, attribute_label(attribute), bid)}


def update_booster(booster_id, amount, attribute):
    """改已有增能（原生或自定义）：写同名组件覆盖，不更新「上次新增」游标。"""
    return create_booster(booster_id, amount, attribute, note='修改已有增能', remember=False)


# ---------------------------------------------------------------- 设置（新增编号区间）

SETTINGS = os.path.join(TOOL, '_data', 'settings.json')
DEFAULT_RANGES = {'booster': (1010, 1020), 'link': (1010, 1020)}


def load_settings():
    try:
        with open(SETTINGS, encoding='utf-8') as fh:
            doc = json.load(fh)
    except (OSError, ValueError):
        doc = {}
    out = dict(doc)
    for kind, default in DEFAULT_RANGES.items():
        lo, hi = doc.get('%s_range' % kind) or default
        try:
            lo, hi = int(lo), int(hi)
        except (TypeError, ValueError):
            lo, hi = default
        if not (1 <= lo <= hi <= 1023):
            lo, hi = default
        out['%s_range' % kind] = [lo, hi]
    return out


def save_settings(**changes):
    doc = load_settings()
    doc.update({k: v for k, v in changes.items() if v is not None})
    os.makedirs(os.path.dirname(SETTINGS), exist_ok=True)
    tmp = SETTINGS + '.tmp'
    with open(tmp, 'w', encoding='utf-8', newline='\n') as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=2)
        fh.write('\n')
    os.replace(tmp, SETTINGS)
    return doc


def range_of(kind):
    return tuple(load_settings()['%s_range' % kind])


def set_range(kind, lo, hi):
    lo, hi = int(lo), int(hi)
    if not (1 <= lo <= hi <= 1023):
        raise RuntimeError('编号区间要在 1~1023 内，且起点 ≤ 终点')
    return save_settings(**{'%s_range' % kind: [lo, hi]})


def free_ids(kind, existing):
    lo, hi = range_of(kind)
    used = set(int(i) for i in existing)
    return [i for i in range(lo, hi + 1) if i not in used]


def next_new_id(kind, existing):
    """区间内按「上次新增 +1」接着找，越过区间尾绕回起点。"""
    lo, hi = range_of(kind)
    last = load_settings().get('last_%s_id' % kind)
    free = free_ids(kind, existing)
    if not free:
        raise RuntimeError('编号区间 %d~%d 已满，把区间改大一点' % (lo, hi))
    start = int(last) + 1 if last is not None else lo
    if start < lo or start > hi:
        start = lo
    for cid in list(range(start, hi + 1)) + list(range(lo, start)):
        if cid in free:
            return cid
    return free[0]


# 兼容旧调用名
def booster_range():
    return range_of('booster')


def set_booster_range(lo, hi):
    return set_range('booster', lo, hi)


def free_booster_ids(existing, lo=None, hi=None):
    if lo is not None:
        used = set(int(i) for i in existing)
        return [i for i in range(int(lo), int(hi) + 1) if i not in used]
    return free_ids('booster', existing)


def next_booster_id(existing):
    return next_new_id('booster', existing)


def link_range():
    return range_of('link')


def set_link_range(lo, hi):
    return set_range('link', lo, hi)


def free_link_ids(existing):
    return free_ids('link', existing)


def next_link_id(existing):
    return next_new_id('link', existing)


def component_ids(prefix):
    if not os.path.isdir(lm.COMPONENTS_DIR):
        return []
    out = []
    for name in os.listdir(lm.COMPONENTS_DIR):
        if name.startswith(prefix) and name.endswith('.json'):
            out.append(name[len(prefix):-5])
    return out
