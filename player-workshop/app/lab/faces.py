# -*- coding: utf-8 -*-
r"""头模 / 外观只读索引（`工坊CLI.cmd faces` 用）：**不写 cpk、不写存档、不写 ~mods**。

为什么要这个：游戏查头模是「按字面资源名」——

    PesConsole/Content/Assets/character/RealFace/SK_<person><组>v<agent>_Face.uasset
    组：0500 -> ep00，0501 -> ep01，Legend -> lg00（官方包里还有 hi00 这种非常规组）

所以「同一个球员有几个头模」= 这个人在官方包 / 工坊包里到底有几个 (组, agent) 资源。
脸模旁边常常还有一份**同名发丝**：character/HairStrands/SK_<person><组>v<agent>_Face.uasset
（跨 person 借脸时要一起改名，否则发型网格缺失，见 faces 输出的 [发丝] 标记）。

外观是另一条轴：cpk 里 PlayerAppearance.bin 的 64 B 块（与 Player.bin 逐条并行），
同一个人的不同卡常常是**不同的一套外观参数**（发型/脸型/肤色…），按 +8..64 去重就是「几种外观」。

数据来源
  · 官方：game\pak\pc3600_console_win.utoc（retoc + AES 列目录，1~2 s / 13k 行）
  · 工坊：~mods\PCWorkshop_Models_P.utoc（未加密，直接读容器路径表）
  · 外观块：live cpk 的 PlayerAppearance.bin
枚举结果缓存在 cache\face-index.json（两份容器的 size/mtime 变了自动重建）。
"""
import hashlib
import json
import os
import re
import subprocess
import time

import store                       # 先 import：它会把 work\ef27-base\libs 加进 sys.path
import facemodel                   # 复用 RETOC / AES_KEY / 组规则

CACHE = os.path.join(store.PROJ, 'cache', 'face-index.json')
FMT = 'ef27-face-index-v1'
# 比 facemodel.ASSET_NAME 宽一点：组不限定 ep/lg（官方有 hi00），裁判等无组名的自然排除
ASSET = re.compile(r'^SK_(\d+)([a-z]{2}\d{2})v(\d+)_Face$')
GROUP_ORDER = ('ep00', 'ep01', 'lg00')
MODS = os.path.join(store.ROOT, 'game', 'PesConsole', 'Content', 'Paks', '~mods')
WORKSHOP_PAK = os.path.join(MODS, 'PCWorkshop_Models_P.utoc')
OFFICIAL_PAK = os.path.join(store.ROOT, 'game', 'pak', 'pc3600_console_win.utoc')


def _order(group):
    return GROUP_ORDER.index(group) if group in GROUP_ORDER else 9


# ---------------------------------------------------------------- 枚举

def _sig():
    """两份容器的 (路径, 大小, mtime)；变化就重建索引。"""
    out = []
    for path in (OFFICIAL_PAK, WORKSHOP_PAK):
        try:
            st = os.stat(path)
            out.append([path, st.st_size, int(st.st_mtime)])
        except OSError:
            out.append([path, 0, 0])
    return out


def _parse(path):
    base = path.rsplit('/', 1)[-1]
    if base.endswith('.uasset'):
        base = base[:-7]
    m = ASSET.match(base)
    if not m:
        return None
    return {'person': int(m.group(1)), 'group': m.group(2), 'agent': int(m.group(3))}


def _collect(paths):
    """容器路径表 → ({person: [(group, agent, extra)]}, {(person, group, agent)})。"""
    faces, hair = {}, set()
    for path in paths:
        is_hair = '/HairStrands/' in path
        if not is_hair and '/RealFace/' not in path:
            continue
        info = _parse(path)
        if not info:
            continue
        key = (info['person'], info['group'], info['agent'])
        if is_hair:
            hair.add(key)
        else:
            faces.setdefault(info['person'], []).append(
                (info['group'], info['agent'], path))
    return faces, hair


def workshop_assets():
    """工坊包： (faces, hair, error)。"""
    if not os.path.isfile(WORKSHOP_PAK):
        return {}, set()
    from modpack.iostore import Container
    try:
        container = Container(WORKSHOP_PAK)
    except Exception as exc:                       # noqa: BLE001  容器损坏也别炸
        raise RuntimeError('读不了工坊脸模包 %s：%s' % (WORKSHOP_PAK, exc))
    return _collect(list(container.paths))


def official_assets():
    """官方包： (faces, hair)；失败抛异常（调用方决定是否降级）。"""
    if not os.path.isfile(OFFICIAL_PAK):
        raise RuntimeError('找不到官方容器 %s' % OFFICIAL_PAK)
    proc = subprocess.run(
        [str(facemodel.RETOC), '--aes-key', facemodel.AES_KEY, 'list', '--path', OFFICIAL_PAK],
        capture_output=True, text=True, encoding='utf-8', errors='replace')
    if proc.returncode != 0:
        raise RuntimeError('retoc 列目录失败：%s' % (proc.stderr or proc.stdout)[-400:])
    paths = []
    for line in proc.stdout.splitlines():
        parts = line.split()
        if len(parts) >= 4 and ('/RealFace/' in line or '/HairStrands/' in line):
            paths.append(parts[-1])
    return _collect(paths)


def build_index(refresh=False):
    """(doc, cached)；doc['persons'] = {str(person): [entry]}，entry 带 hair 标记。"""
    sig = _sig()
    if not refresh:
        try:
            with open(CACHE, encoding='utf-8') as fh:
                doc = json.load(fh)
            if doc.get('format') == FMT and doc.get('signature') == sig:
                doc['cached'] = True
                return doc
        except (OSError, ValueError):
            pass

    persons = {}
    errors = []
    sources = {}

    try:
        off_faces, off_hair = official_assets()
    except Exception as exc:                       # noqa: BLE001  retoc 缺失/被拦 → 只列工坊
        off_faces, off_hair = {}, set()
        errors.append('官方包：%s' % exc)
    try:
        ws_faces, ws_hair = workshop_assets()
    except Exception as exc:                       # noqa: BLE001
        ws_faces, ws_hair = {}, set()
        errors.append('工坊包：%s' % exc)

    for source, table, hair_set in (('official', off_faces, off_hair),
                                    ('workshop', ws_faces, ws_hair)):
        for person, items in table.items():
            for group, agent, extra in items:
                persons.setdefault(str(person), []).append({
                    'group': group, 'agent': agent, 'source': source,
                    ('chunk' if source == 'official' else 'path'): extra,
                    'hair': (person, group, agent) in hair_set,
                    'name': facemodel.face_name(person, group, agent)})
        sources[source] = {'pak': os.path.basename(
            OFFICIAL_PAK if source == 'official' else WORKSHOP_PAK),
            'faces': sum(len(v) for v in table.values()), 'hair': len(hair_set)}
    for entries in persons.values():
        entries.sort(key=lambda e: (_order(e['group']), e['agent']))

    doc = {'format': FMT, 'built': time.strftime('%Y-%m-%dT%H:%M:%S'),
           'signature': sig, 'cached': False, 'errors': errors,
           'sources': sources,
           'persons': persons}
    try:
        os.makedirs(os.path.dirname(CACHE), exist_ok=True)
        with open(CACHE, 'w', encoding='utf-8', newline='\n') as fh:
            json.dump(doc, fh, ensure_ascii=False)
    except OSError:
        pass
    return doc


# ---------------------------------------------------------------- 组装视图

def _built_containers(person):
    """我们自己打过（或要打）的脸模容器名 → 是否已存在。"""
    out = set()
    try:
        names = os.listdir(MODS)
    except OSError:
        return out
    prefix = 'PCFace_%dv' % person
    for name in names:
        if name.startswith(prefix) and name.endswith('_P.utoc'):
            out.add(name[:-5])
    return out


def faces_for(person, doc=None):
    person = int(person)
    doc = doc or build_index()
    entries = doc['persons'].get(str(person), [])
    built = _built_containers(person)
    out = []
    for e in entries:
        container = 'PCFace_%dv%04d_P' % (person, e['agent'])
        out.append({'group': e['group'], 'agent': e['agent'], 'source': e['source'],
                    'name': e['name'], 'hair': bool(e.get('hair')),
                    'container': container, 'in_pack': True,
                    'built': container in built})
    return out


_CPK = None


def _cpk_tables():
    """(ids, appearance_blocks)——按进程缓存，避免每次重读 36 MB cpk。"""
    global _CPK
    if _CPK is None:
        c = store.read_cpk()
        praw = store._nc().unwrap(c.read(store.PLAYER))
        araw = store._nc().unwrap(c.read(store.APPEARANCE))
        ids = store.player_ids(praw)
        mapping, _orphans, blocks = store.appearance_layout(ids, araw)
        aligned = [blocks[j] if j is not None else bytes(store.APP_REC) for j in mapping]
        _CPK = (ids, aligned)
    return _CPK


def appearance_variants(person):
    """该 person 的卡 → 外观块去重（按 +8..64，头部 +0/+4 是卡号派生，不参与去重）。"""
    import appearance as _app
    ids, blocks = _cpk_tables()
    default = _app.default_block()
    groups = {}
    for i, card_id in enumerate(ids):
        if (card_id & 0xFFFFFFF) != int(person):
            continue
        block = blocks[i]
        key = hashlib.sha1(block[8:]).hexdigest()[:8]
        item = groups.setdefault(key, {'key': key, 'count': 0, 'cards': [],
                                       'designs': [], 'is_default': block == default})
        item['count'] += 1
        item['cards'].append(card_id)
        label = store.design_label((card_id >> 40) & 0xFF)
        if label not in item['designs']:
            item['designs'].append(label)

    out = []
    for key, item in sorted(groups.items(), key=lambda kv: (-kv[1]['count'], kv[1]['key'])):
        item['cards'].sort()
        item['designs'].sort()
        item['representative'] = item['cards'][0]
        out.append(item)
    return out


def appearance_fields(person, key):
    """某个外观变体（key = sha1(块 +8..64)[:8]）的 107 个字段。"""
    import appearance as _app
    ids, blocks = _cpk_tables()
    for i, card_id in enumerate(ids):
        if (card_id & 0xFFFFFFF) != int(person):
            continue
        block = blocks[i]
        if hashlib.sha1(block[8:]).hexdigest()[:8] == key:
            return _app.read(block)
    raise RuntimeError('person %d 没有外观组合 %s（可能 cpk 已经变了，--refresh 重跑）'
                       % (person, key))


def detail(person, fields=False, refresh=False):
    """一次性拿全：卡数 / 头模列表 / 外观组合（给 CLI 和 GUI 用）。"""
    person = int(person)
    doc = build_index(refresh=refresh)
    variants = appearance_variants(person)
    if fields:
        import appearance as _app
        ids, blocks = _cpk_tables()
        for item in variants:
            i = ids.index(item['representative'])
            item['fields'] = _app.read(blocks[i])
    name = store.names_table().get(str(person), '')
    if not name and variants:
        name = store.name_for_card(variants[0]['representative']) or ''
    faces = faces_for(person, doc=doc)
    counts = {'official': sum(1 for f in faces if f['source'] == 'official'),
              'workshop': sum(1 for f in faces if f['source'] == 'workshop'),
              'built': sum(1 for f in faces if f['built']),
              'hair': sum(1 for f in faces if f['hair'])}
    import config as _config
    return {'person': person, 'name': name,
            'cards': sum(v['count'] for v in variants),
            'faces': faces, 'face_count': counts, 'appearance': variants,
            'index': {'built': doc.get('built'), 'cached': bool(doc.get('cached')),
                      'errors': doc.get('errors') or [], 'sources': doc.get('sources') or {}},
            'person_range': list(_config.person_range())}
