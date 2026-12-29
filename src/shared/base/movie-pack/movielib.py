# -*- coding: utf-8 -*-
"""影片（动态背景）逻辑层 —— 不解析命令行、不打印，出错抛 `MovieError`。

调用方：
  - `cli.py`：命令行薄壳（打印 + 退出码）
  - `work\\ef27-card-redraw\\redraw_movie.py`：卡面重绘 GUI 的「动效影片」块

事实依据见 `ef27-card-face` §8.14 与 `README.md`：
  卡号 bits 44-47 = 设计码、bits 28-43 = 期次 → `<设计>_<期次>_<槽>_v.usm`；
  别名走 `anim-map.csv`；影片按「设计码+期次」共享（不是单卡）；
  合法 pak 打进 `~mods` 即可覆盖 `game\\pak\\pc7000` 里的同名影片。
"""
from __future__ import annotations

import csv
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import maker

ROOT = maker.ROOT
STUDIO = HERE.parents[3]                       # 开发树：EF27-Studio

# 共享 cue4parse 参数（V3: GAME_UE5_7 + studio\tools\asset-decoder\*.usmap）。
for _cue_pkg in (HERE.parent / 'card-render' / 'cardrender', HERE / 'cardrender'):
    if _cue_pkg.is_dir() and str(_cue_pkg) not in sys.path:
        sys.path.insert(0, str(_cue_pkg))
import cue_env  # noqa: E402

DATA = HERE / '_data'
OUT = DATA / 'out'
EXPORTS = DATA / 'exports'
CACHE = DATA / 'tmp'
PKG_DIR = ROOT / 'game' / 'pak'
MODS = Path(os.environ.get('EF27_MODS_DIR')
            or (ROOT / 'game' / 'PesConsole' / 'Content' / 'Paks' / '~mods'))
ANIM_MAP = STUDIO / 'src' / 'shared' / 'base' / 'card-render' / 'cardrender' / 'anim-map.csv'
SAVE = ROOT / 'data' / 'gateway' / 'my-team.sqlite3'
CUE = cue_env.cue_exe()
ANIM_CACHE = DATA / 'cache' / 'anim' / 'src'
MOVIES_CACHE = DATA / 'movies'      # 影片库里取出来的片子（按需，一次一支）

DEFAULT_ENTRY = 'PlayerCard'
DEFAULT_SLOT = 'f02'
# 官方影片名形如 0500_316_f02_v.usm；工坊/自制是 <hash>_v.usm。
# 只有"覆盖官方影片名"的包才算本工具打的（删包时据此保护作者包）。
OFFICIAL_NAME = re.compile(r'^[0-9a-f]{4}_\d+_f\d\d_v\.usm$')
# 更宽的'官方命名'（含 b08/m06 等非 f02 槽位），只用于分类显示，不用于删包判定
OFFICIAL_ANY = re.compile(r'^[0-9a-f]{4}(_\d+)?_[a-z]\d\d(_lim|_max)?_v\.usm$')
# 取槽位（f02 / f05 / f10 / b08 / m06 …）；工坊 hash 名取不到 → None
SLOT_RE = re.compile(r'^[0-9a-f]{4}(_\d+)?_([a-z]\d\d)(_lim|_max)?_v\.usm$')

_PAK_CACHE = {}
_NAMES_CACHE = {}


class MovieError(Exception):
    """可直接展示给用户的错误。"""


# ------------------------------------------------------------------ 容器读取

def read_index(pak):
    """只读 footer + 索引区（几十 KB），返回 mount/seed/names。"""
    p = Path(pak)
    st = p.stat()
    key = (str(p), st.st_size, st.st_mtime_ns)
    hit = _PAK_CACHE.get(key)
    if hit:
        return hit
    size = st.st_size
    with open(p, 'rb') as f:
        f.seek(size - 204)
        foot = f.read(204)
        if int.from_bytes(foot[:4], 'little') != maker.MAGIC:
            raise MovieError('%s 不是 v11 pak' % p.name)
        ioff = int.from_bytes(foot[8:16], 'little')
        f.seek(ioff)
        region = f.read(size - 204 - ioff)
    flag = region[-1] if region else 0
    if flag == 1:
        body = region[:-17] if len(region) % 16 != 1 else region[:-1]
        c = maker.Cipher(maker.algorithms.AES(maker.load_key()), maker.modes.ECB()).decryptor()
        plain = c.update(body) + c.finalize()
    else:
        plain = region
    mount, q = maker.read_fstring(plain, 0)
    seed = int.from_bytes(plain[q + 4: q + 12], 'little')
    at = q + 4 + 8 + 4 + 36 + 4          # count, seed, hasphi, phi(36), hasfdi → fdi_off
    fdi_off = int.from_bytes(plain[at: at + 8], 'little')
    dirs, _ = maker.parse_dir_map(plain, fdi_off - ioff)
    names = {n: (d, loc) for d, fs in dirs for n, loc in fs}
    info = dict(path=str(p), mount=mount, seed=seed, names=names, count=len(names))
    if len(_PAK_CACHE) > 200:
        _PAK_CACHE.clear()
    _PAK_CACHE[key] = info
    return info


def all_paks():
    """所有非空的基础 `.pak`（含作者/自制 mod；调用方自己筛）。"""
    out = []
    for p in sorted(PKG_DIR.glob('*.pak')):
        try:
            info = read_index(p)
        except Exception:                     # noqa: BLE001  不是 v11 / 空壳 pak
            continue
        if info['count']:
            out.append(info)
    return out


# ------------------------------------------------------------------ 名字解析

def parse_target(target):
    """14 位卡号 / `0500/316` / `0500_316` / `0500_316_f02` → (design, period, slot)。"""
    s = str(target).strip()
    if re.fullmatch(r'\d{6,}', s):
        cid = int(s)
        return ('%02x%02x' % ((cid >> 44) & 0xF, (cid >> 40) & 0xF),
                (cid >> 28) & 0xFFF, DEFAULT_SLOT)
    m = re.fullmatch(r'([0-9a-fA-F]{4})[/_]([0-9]+)(?:[/_]([a-z]\d{2}))?', s)
    if not m:
        raise MovieError('看不懂的目标：%r（要 14 位卡号，或 0500/316，或 0500_316_f02）' % s)
    return (m.group(1).lower(), int(m.group(2)), m.group(3) or DEFAULT_SLOT)


def layer_of(design, period, slot=DEFAULT_SLOT):
    return '%s_%d_%s' % (design, period, slot)


def movie_file(layer):
    """实际文件名：<层名>_v.usm（层名已含槽位，`_v` 是 video 标记）。"""
    return layer + '_v.usm'


def alias_of(layer):
    """`anim-map.csv`：<设计>_<期次>_<槽> → 实际共用资源名。"""
    if not ANIM_MAP.exists():
        return None
    with open(ANIM_MAP, encoding='utf-8-sig') as f:
        for row in csv.reader(f):
            if len(row) >= 2 and row[0].strip() == layer:
                return row[1].strip()
    return None


def resolve(target):
    """目标 → {design, period, slot, layer, alias, real_layer}。"""
    design, period, slot = parse_target(target)
    layer = layer_of(design, period, slot)
    alias = alias_of(layer)
    return dict(design=design, period=period, slot=slot, layer=layer,
                alias=alias, real_layer=alias or layer)


def find_movie(layer):
    """在基础包里找 <层名>_v.usm（layer 传入的应是已换算别名的层名）。"""
    f = movie_file(layer)
    return [i for i in all_paks() if f in i['names']]


def movie_paks():
    """`~mods` 里**声明了影片**的包。"""
    out = []
    if not MODS.exists():
        return out
    for p in sorted(MODS.glob('*.pak')):
        try:
            info = read_index(p)
        except Exception:                     # noqa: BLE001
            continue
        if info['count'] and any(n.endswith('.usm') for n in info['names']) and 'Movies' in info['mount']:
            out.append(info)
    return out


def is_ours(info):
    """只把"覆盖官方影片名"的包算成我们打的（作者的工坊/StockMini 包是 hash 名）。"""
    return any(OFFICIAL_NAME.match(n) for n in info['names'])


def stated_name(target):
    """某一期当前的影片名（含别名换算），拿它去查 cue4parse / 列表。"""
    r = resolve(target)
    return movie_file(r['real_layer'])


# ------------------------------------------------------------------ 存档统计

def save_copy():
    """存档是 WAL，直接 ro 打开在受限环境会失败 → 拷一份到 `_data\\tmp`。"""
    if not SAVE.exists():
        return None
    CACHE.mkdir(parents=True, exist_ok=True)
    dst = CACHE / 'my-team.copy.sqlite3'
    if (not dst.exists()) or dst.stat().st_mtime < SAVE.stat().st_mtime:
        shutil.copy2(SAVE, dst)
        for ext in ('-wal', '-shm'):
            src = SAVE.with_name(SAVE.name + ext)
            if src.exists():
                shutil.copy2(src, dst.with_name(dst.name + ext))
    return dst


def players():
    db = save_copy()
    if not db:
        return []
    con = sqlite3.connect('file:///%s?mode=ro' % str(db).replace('\\', '/'), uri=True)
    try:
        rows = con.execute('select id, json from gameplayers').fetchall()
    finally:
        con.close()
    out = []
    for pid, js in rows:
        name = None
        try:
            name = (json.loads(js) or {}).get('player_name')
        except Exception:                     # noqa: BLE001
            pass
        out.append((int(pid), name))
    return out


def affected(design, period, limit=None):
    """这一期在你的球队里有哪些卡（读存档副本，只读）。"""
    want = (design.lower(), int(period))
    rows = [r for r in players()
            if ('%02x%02x' % ((r[0] >> 44) & 0xF, (r[0] >> 40) & 0xF), (r[0] >> 28) & 0xFFF) == want]
    return rows if limit is None else rows[:limit]


def affected_by_layer(real_layer, limit=None):
    """这一支影片**实际**影响哪些卡：按换算后的层名统计。

    2026-11-29：换片只换 f02，而 f02 常被多期共用（`0601_493_f02` 同时被 524/555/543… 指到），
    只看「本期次」会少算（van Dijk 555 显示 1 张，实际这档里 2 张）。
    """
    out = []
    for pid, name in players():
        try:
            r = resolve(pid)
        except (MovieError, ValueError):
            continue
        if r['real_layer'] == real_layer:
            out.append((pid, name))
    return out if limit is None else out[:limit]


# ------------------------------------------------------------------ 出包 / 装包

def build_pak(target, usm, name=None, out_dir=None):
    """出一片覆盖该期**主体动效 f02** 的 pak。返回 dict(pak, layer, mount, seed, size, affected)。

    2026-11-29 用户定：换 USM **只改 f02（主体动效）**；f05（辅助动效）、f10（卡面流光）都不动。
    所以 target 里就算写了 `_f05` / `_f10`，这里也一律落成 f02。
    """
    r = resolve(target)
    if r['slot'] != DEFAULT_SLOT:
        layer0 = layer_of(r['design'], r['period'], DEFAULT_SLOT)
        r = dict(design=r['design'], period=r['period'], slot=DEFAULT_SLOT,
                 layer=layer0, alias=alias_of(layer0),
                 real_layer=alias_of(layer0) or layer0)
    layer = r['real_layer']
    hits = find_movie(layer)
    if hits:
        mount, seed = hits[0]['mount'], hits[0]['seed']
    else:
        movie_paks_base = [i for i in all_paks() if 'Movies' in i['mount'] and i['path'].endswith('.pak')]
        if not movie_paks_base:
            raise MovieError('找不到任何影片基础包（pc7000？）')
        mount, seed = movie_paks_base[0]['mount'], movie_paks_base[0]['seed']
    src = Path(usm)
    if not src.exists():
        raise MovieError('USM 不存在：%s' % src)
    data = src.read_bytes()
    if data[:4] != b'CRID':
        raise MovieError('不是 USM（开头不是 CRID）：%s' % src)
    name = name or ('CF%s_P' % str(r['period']).zfill(6))
    if not name.endswith('_P'):
        name += '_P'
    blob = maker.build([('%s/%s' % (DEFAULT_ENTRY, movie_file(layer)), data)],
                       mount=mount, seed=seed, encrypt=True)
    out_dir = Path(out_dir) if out_dir else OUT
    out_dir.mkdir(parents=True, exist_ok=True)
    pak = out_dir / (name + '.pak')
    pak.write_bytes(blob)
    back = maker.parse(blob, maker.load_key())
    names = {n for _, fs in back['fdi_dirs'] for n, _ in fs}
    if back['count'] != 1 or movie_file(layer) not in names:
        raise MovieError('出包自检失败（%d 条 / %s），不要安装' % (back['count'], movie_file(layer)))
    return dict(pak=pak, layer=layer, mount=mount, seed=seed, size=len(blob), target=r)


def install(pak, mods=None):
    """把 pak 拷进 `~mods`；游戏占用/无权限时抛 OSError。"""
    pak = Path(pak)
    if not pak.exists():
        raise MovieError('找不到 %s' % pak)
    dst = Path(mods or MODS) / pak.name
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(pak, dst)
    return dst


def uninstall_one(name):
    p = Path(MODS) / (name if name.endswith('.pak') else name + '.pak')
    if not p.exists():
        raise MovieError('~mods 里没有 %s' % p.name)
    p.unlink()
    return p


def uninstall_all():
    """删掉**本工具打的**影片包（作者的 hash 名包不动）。"""
    killed = []
    for info in movie_paks():
        if is_ours(info):
            p = Path(info['path'])
            p.unlink()
            killed.append(p)
    return killed


def cue_scan(name, timeout=180):
    """用 cue4parse -l 数同名条目（>1 = 我们的包挂上了）。输出走临时文件，不走管道。"""
    if not CUE.exists():
        return None
    CACHE.mkdir(parents=True, exist_ok=True)
    tmp = CACHE / 'cue_out.txt'
    try:
        with open(tmp, 'w', encoding='utf-8', errors='replace') as fh:
            subprocess.run([str(CUE), '-i', str(ROOT / 'game'), '-k', maker.load_key().hex(),
                            *cue_env.args(), '-p', '*%s*' % name, '-l'],
                           cwd=str(CUE.parent), stdout=fh, stderr=subprocess.STDOUT, timeout=timeout)
    except Exception:                         # noqa: BLE001
        return None
    m = re.search(r'Added wildcard:.*\((\d+) matches?\)', tmp.read_text('utf-8', 'replace'))
    return int(m.group(1)) if m else None


def extract(target, out=None):
    """取原片：优先从基础包直接取（stored 条目），压缩条目回落历史解压缓存。"""
    r = resolve(target)
    layer = r['real_layer']
    hits = find_movie(layer)
    if not hits:
        raise MovieError('基础包里没有 %s' % movie_file(layer))
    pak = Path(hits[0]['path'])
    payload = None
    try:
        got = maker.extract(str(pak), movie_file(layer))
        if got:
            payload = got[0]
    except Exception:                         # noqa: BLE001  压缩条目
        payload = None
    dst = Path(out) if out else (EXPORTS / (layer + '_v.usm'))
    dst.parent.mkdir(parents=True, exist_ok=True)
    if payload:
        dst.write_bytes(payload)
        return dict(path=dst, source='%s（直接取）' % pak.name, size=len(payload))
    cache = ANIM_CACHE / (layer + '_v')
    cand = sorted(cache.rglob('*.usm')) if cache.exists() else []
    if not cand:
        raise MovieError('%s 是压缩条目，且没有历史解压缓存；先跑一次游戏让它缓存' % pak.name)
    shutil.copy2(cand[0], dst)
    return dict(path=dst, source='历史解压缓存（压缩条目）', size=dst.stat().st_size)


def status():
    """`~mods` 里的影片包 + 是否覆盖官方名。"""
    out = []
    for info in movie_paks():
        out.append(dict(name=Path(info['path']).name,
                        path=info['path'],
                        mount=info['mount'],
                        movies=[n for n in info['names'] if n.endswith('.usm')],
                        ours=is_ours(info)))
    return out


# ------------------------------------------------------------------ 影片库（目录 + 按需取片）

def _iter_pak_files():
    """(pak 路径, 'base'|'mods')；base = game\\pak，mods = ~mods。"""
    for p in sorted(PKG_DIR.glob('*.pak')):
        yield p, 'base'
    if MODS.exists():
        for p in sorted(MODS.glob('*.pak')):
            yield p, 'mods'


def slot_of(name):
    """影片名里的槽位（0501_295_f02_v.usm → 'f02'；hash 名 → None）。"""
    m = SLOT_RE.match(name or '')
    return m.group(2) if m else None


def catalog():
    """列出**所有容器里已有的 .usm**（只读索引，不导出）。

    返回 [{name, official, base:[pak名], mods:[pak名], where, overridden, tag}]。
    `overridden=True` 表示 ~mods 里有同名包会盖掉它；取原片仍直接读基础包，不受影响。
    """
    out = {}
    for p, kind in _iter_pak_files():
        try:
            info = read_index(p)
        except Exception:                     # noqa: BLE001
            continue
        if not info['count']:
            continue
        for n in info['names']:
            if not n.endswith('.usm'):
                continue
            e = out.setdefault(n, dict(name=n, official=bool(OFFICIAL_ANY.match(n)),
                                       base=[], mods=[]))
            (e['base'] if kind == 'base' else e['mods']).append(p.name)
    for e in out.values():
        e['where'] = e['base'][0] if e['base'] else (e['mods'][0] if e['mods'] else '')
        e['overridden'] = bool(e['mods'])
        e['slot'] = slot_of(e['name']) or '其它'
        if e['official']:
            e['tag'] = '官方'
        elif e['base']:
            e['tag'] = '官方·其它'
        else:
            e['tag'] = '工坊/自制'
    return sorted(out.values(), key=lambda e: (not e['official'], e['name']))


def fetch(name, out=None):
    """把影片库里的一支取成本地文件。

    优先级：① 直接读基础包条目（**绕过 ~mods**，保证是原片）→ ② 历史解压缓存 → ③ cue4parse 兜底。
    默认落到 `_data\\movies\\<名字>`；已存在直接复用。
    """
    if not name.endswith('.usm'):
        name += '.usm'
    dst = Path(out) if out else (MOVIES_CACHE / name)
    if dst.exists() and dst.stat().st_size > 4:
        return dict(path=dst, source='本地缓存', size=dst.stat().st_size, cached=True)
    entry = {e['name']: e for e in catalog()}.get(name)
    if not entry:
        raise MovieError('影片库里没有 %s' % name)
    dst.parent.mkdir(parents=True, exist_ok=True)

    for pak_name in entry['base'] + entry['mods']:   # ① 基础包 / 工坊包的原始条目（都绕开 cue4parse）
        pak_path = PKG_DIR / pak_name if pak_name in entry['base'] else MODS / pak_name
        try:
            got = maker.extract(str(pak_path), name)
        except Exception:                     # noqa: BLE001  压缩条目
            got = None
        if got:
            dst.write_bytes(got[0])
            where = '基础包' if pak_name in entry['base'] else '工坊包'
            return dict(path=dst, source='%s %s（原始条目）' % (where, pak_name),
                        size=len(got[0]), cached=False)

    layer = name[:-4]                         # <层名>_v.usm → <层名>_v
    cache_dir = ANIM_CACHE / layer
    cand = sorted(cache_dir.rglob('*.usm')) if cache_dir.exists() else []
    if cand:                                  # ② 历史解压缓存（原片）
        shutil.copy2(cand[0], dst)
        return dict(path=dst, source='历史解压缓存（原片）', size=dst.stat().st_size, cached=False)

    if CUE.exists():                          # ③ cue4parse 兜底
        CACHE.mkdir(parents=True, exist_ok=True)
        tmp = CACHE / 'fetch'
        tmp.mkdir(parents=True, exist_ok=True)
        with open(CACHE / 'cue_fetch.txt', 'w', encoding='utf-8', errors='replace') as fh:
            try:
                subprocess.run([str(CUE), '-i', str(ROOT / 'game'), '-k', maker.load_key().hex(),
                                *cue_env.args(), '-p', '*Movies/PlayerCard/%s' % name,
                                '-o', str(tmp), '-f', 'raw', '-y'],
                               cwd=str(CUE.parent), stdout=fh, stderr=subprocess.STDOUT, timeout=300)
            except Exception as e:            # noqa: BLE001
                raise MovieError('cue4parse 导出失败：%s' % e)
        found = sorted(tmp.rglob(name))
        if found:
            shutil.copy2(found[0], dst)
            return dict(path=dst, source='cue4parse 兜底（若有 ~mods 覆盖，取到的是覆盖版本）',
                        size=dst.stat().st_size, cached=False)
    raise MovieError('%s 取不出来（压缩条目且无缓存）' % name)



