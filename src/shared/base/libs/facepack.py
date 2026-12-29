# -*- coding: utf-8 -*-
"""卡面资源（通用层）：工坊原画 → `~mods\\CardFace` 容器。

自制卡（cardlab 造的卡、工坊卡）要显示卡面，必须有**完整 10 个资源**：
`Player\\<卡号>_{_,_b,_m,_l,f}` ＋ `Player\\Variation2022\\<卡号>_{_,_b,_m,_l,f}`。
少一层游戏里就缺图（2026-12-11 用 swapper 验证过）。本模块只做三件事：

1. 读工坊容器快照里的原画（BGRA，`_`/`_b`/`_m` 180×180、`_l` 512×736、`f` 512×512）；
2. 组 10 条资源（**尺寸原样**，不重采样、不烘布局——工坊卡 `_`/`_b` 不透明、`_l`/`f`/`_m` 是抠图，
   混推会把整卡面当人物层）；
3. 写 `~mods` 容器（走 `modpack`，容器名 `CF<卡号后6位>_P`）。

用法（工具里 import，两行）：

    import facepack
    facepack.pack(89055610056649, facepack.layers(89055610058935))   # 模板卡的层搬给新卡号

CLI（卡面出包 / 卸载 / 查看）：

    python -B work\\ef27-base\\libs\\facepack.py --card 89055610056649 --from 89055610058935
    ... --list          只看层（尺寸/透明度）
    ... --dry-run       只组条目，不写盘
    ... --frame <目录>  用自己的图：f.png / *_l.png / *_.png / *_b.png / *_m.png
    ... --out <目录>    出包到别处（默认直接装进 ~mods\\CardFace）
    ... --revert        卸载这张卡的卡面
"""
import argparse
import json
import os
import struct
import sys
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE.parent                      # work\ef27-base
WORK = BASE.parents[2]                  # EF27-Studio

sys.path.insert(0, str(BASE / 'mod-pack'))


def _find_root(start):
    """找含 game 与 data 的游戏根（同 live_publish 的口径）。"""
    env = os.environ.get('EF27_GAME_ROOT')
    if env and (Path(env) / 'game').is_dir():
        return Path(env)
    hint = WORK / 'root-path.txt'
    try:
        raw = hint.read_text(encoding='utf-8').strip().strip('"')
    except OSError:
        raw = ''
    if raw and (Path(raw) / 'game').is_dir() and (Path(raw) / 'data').is_dir():
        return Path(raw)
    d = Path(start)
    for _ in range(8):
        if (d / 'game').is_dir() and (d / 'data').is_dir():
            return d
        if d.parent == d:
            break
        d = d.parent
    return Path(start).parents[1] if len(Path(start).parents) > 1 else Path(start)


ROOT = _find_root(HERE)

CONTENT = 'PesConsole/Content/Assets/ui/Data/Thumbnail/Player/'
WORKSHOP = 'PCWorkshop_Portraits_P'
ORDER = ('f', '_l', '_', '_b', '_m')
BYTES = ('_', '_b', '_m', '_l', 'f')
TEMPLATE = {'f': 'portrait_large', '_l': 'portrait_large', '_': 'portrait_small',
            '_b': 'portrait_small', '_m': 'portrait_small'}
MODS = ROOT / 'game' / 'PesConsole' / 'Content' / 'Paks' / '~mods'
MOD_SUBDIR = 'CardFace'             # 2026-11-27 实测：游戏会递归扫描 ~mods 的子目录
MODS_ENV = 'EF27_SHOP_SNAPSHOT'     # 直接指定工坊快照目录（含 index/ 与原画 ucas）

_INDEX = {}
_ART = {}


# ---------------------------------------------------------------- 工坊原画

def shop_dir():
    """工坊原画快照目录（含 `index/manifest.json` + `original\\<工坊>.ucas`）。

    环境变量 `EF27_SHOP_SNAPSHOT` 优先，其次扫 `work\\*\\_data\\pc1000`
    （card-redraw 的导出快照就在那儿）。读不到返回 None。
    """
    env = os.environ.get(MODS_ENV)
    if env and (Path(env) / 'index' / 'manifest.json').is_file():
        return Path(env)
    for p in sorted((WORK / 'src' / 'tools').glob('*/_data/pc1000')):
        if (p / 'index' / 'manifest.json').is_file():
            return p
    return None


def container(root=None):
    """工坊原画容器：快照里的 `original\\PCWorkshop_Portraits_P.ucas`，退到游戏 `~mods` 同名文件。"""
    d = Path(root) if root else shop_dir()
    if d is not None:
        p = d / 'original' / (WORKSHOP + '.ucas')
        if p.is_file():
            return p
    p = MODS / (WORKSHOP + '.ucas')
    return p if p.is_file() else None


def index(root=None):
    """`{basename: chunk_id}` + 块表；容器快照的索引三件套（manifest / chunk_blocks / streams）。"""
    d = Path(root) if root else shop_dir()
    key = str(d)
    if key in _INDEX:
        return _INDEX[key] or None
    if d is None:
        _INDEX[key] = {}
        return None
    try:
        manifest = json.loads((d / 'index' / 'manifest.json').read_text('utf-8'))['chunk_paths']
        blocks_of = json.loads((d / 'index' / 'chunk_blocks.json').read_text('utf-8'))
        rows = json.loads((d / 'index' / 'streams.json').read_text('utf-8'))
        blocks = [(r['offset'], r['clen'], r['ulen']) for r in rows]
    except (OSError, ValueError, KeyError, TypeError):
        _INDEX[key] = {}
        return None
    by_base = {}
    for cid, path in manifest.items():
        by_base.setdefault(path.rsplit('/', 1)[-1], cid)
    _INDEX[key] = {'by_base': by_base, 'blocks_of': blocks_of, 'blocks': blocks}
    return _INDEX[key]


def _payload(fh, chunk_id, idx):
    a, b = idx['blocks_of'][chunk_id]
    parts = []
    for i in range(a, b):
        off, clen, _ulen = idx['blocks'][i]
        fh.seek(off)
        parts.append(zlib.decompress(fh.read(clen)))
    return b''.join(parts)


def _decode(payload):
    """工坊原画块 → PIL 图（像素是 BGRA，尾部带宽高）。"""
    from PIL import Image
    if len(payload) < 40:
        return None
    w, h = struct.unpack_from('<II', payload, len(payload) - 24)
    if not (0 < w <= 4096 and 0 < h <= 4096):
        return None
    need = w * h * 4
    start = len(payload) - 24 - need
    if start < 0:
        return None
    px = payload[start:start + need]
    buf = bytearray(need)
    buf[0::4] = px[2::4]
    buf[1::4] = px[1::4]
    buf[2::4] = px[0::4]
    buf[3::4] = px[3::4]
    return Image.frombytes('RGBA', (w, h), bytes(buf))


def alpha_ratio(img):
    """全透明像素占比（>20% 视为人物层/抠图，与加卡器 `custom_card_layers` 同算法）。"""
    a = img.convert('RGBA').getchannel('A').histogram()
    return a[0] / float(sum(a) or 1)


def layers(card_id, root=None):
    """卡号 → 工坊原画的**全部 5 层** `{f,_l,_,_b,_m}`（缺的键没有），带缓存。"""
    cid = str(card_id)
    key = (cid, str(root))
    if key in _ART:
        return _ART[key]
    out = {}
    idx = index(root)
    path = container(root)
    if idx and path is not None:
        names = {'_l': '%s_l.uasset', 'f': '%sf.uasset', '_': '%s_.uasset',
                 '_b': '%s_b.uasset', '_m': '%s_m.uasset'}
        for name, pat in names.items():
            chunk = idx['by_base'].get(pat % cid)
            if not chunk:
                continue
            try:
                with open(path, 'rb') as fh:
                    img = _decode(_payload(fh, chunk, idx))
            except Exception:                 # noqa: BLE001
                continue
            if img is not None:
                out[name] = img
    _ART[key] = out
    return out


def png_layers(folder):
    """本地图目录 → 层字典：`f.png` / `*_l.png` / `*_.png` / `*_b.png` / `*_m.png`。"""
    from PIL import Image
    out = {}
    for p in sorted(Path(folder).glob('*.png')):
        name = p.name.lower()
        if name.endswith('_l.png'):
            key = '_l'
        elif name.endswith('_b.png'):
            key = '_b'
        elif name.endswith('_m.png'):
            key = '_m'
        elif name.endswith('_.png'):
            key = '_'
        elif name.endswith('f.png'):
            key = 'f'
        else:
            continue
        with Image.open(p) as im:
            out[key] = im.convert('RGBA')
    return out


# ---------------------------------------------------------------- 出包

def short_name(card_id):
    """容器名必须短：≥19 字符的 `CF_<14位卡号>_P` 不被挂载；取后 6 位 → `CF297559_P`。"""
    digits = ''.join(ch for ch in str(card_id) if ch.isdigit())[-6:]
    return 'CF%s_P' % digits


def mod_dir():
    return MODS / MOD_SUBDIR


def missing(layer_map):
    return [k for k in ORDER if layer_map.get(k) is None]


def items(card_id, layer_map):
    """一整套层 → 10 条资源条目（5 层 × 2 目录）；尺寸原样。"""
    from modpack import image_item
    lack = missing(layer_map)
    if lack:
        raise RuntimeError('缺层：%s（自制卡必须是完整 10 个资源）' % '、'.join(lack))
    out = {}
    for suffix in BYTES:
        image = layer_map[suffix].convert('RGBA')
        for base in ('', 'Variation2022/'):
            out[CONTENT + base + str(card_id) + suffix] = image_item(image, TEMPLATE[suffix])
    return out


def pack(card_id, layer_map=None, out=None, name=None):
    """卡号 + 一整套层 → `~mods` 容器（默认直接装进 `~mods\\CardFace`）。

    不给 `layer_map` 就用**该卡自己的工坊原画**。返回 (三个文件, items)。
    """
    from modpack import write_mod
    layer_map = layers(card_id) if layer_map is None else layer_map
    entries = items(card_id, layer_map)
    name = name or short_name(card_id)
    folder = Path(out) if out else mod_dir()
    folder.mkdir(parents=True, exist_ok=True)
    for ext in ('.pak', '.utoc', '.ucas'):
        old = folder / (name + ext)
        if old.is_file():
            try:
                old.unlink()
            except OSError as exc:
                raise RuntimeError(
                    '旧容器删不掉（%s）：%s\n'
                    '  通常是别的进程（杀软扫描 / 游戏 / 资源管理器预览）还开着它；'
                    '关掉后重试，或用 --out 出到别处再手动替换。' % (old.name, exc))
    files = write_mod(folder, name, entries)
    return files, entries


def revert(card_id, name=None, out=None):
    """卸载这张卡的卡面（删 `~mods\\CardFace` 里的容器，含旧命名残留）。返回 (删掉, 失败)。"""
    folder = Path(out) if out else mod_dir()
    names = [name or short_name(card_id), 'CF_%s_P' % card_id]
    removed, failed = [], []
    for base in names:
        for ext in ('.pak', '.utoc', '.ucas'):
            p = folder / (base + ext)
            if not p.is_file():
                continue
            try:
                p.unlink()
                removed.append(p.name)
            except OSError as exc:
                failed.append((p.name, str(exc)))
    return removed, failed


def report(card_id, layer_map, entries=None):
    print('卡号 %s：%d 层' % (card_id, len(layer_map)))
    for key in ORDER:
        img = layer_map.get(key)
        if img is None:
            print('  %-3s 缺' % key)
            continue
        print('  %-3s %-11s alpha0=%.3f  %s'
              % (key, '%d×%d' % img.size, alpha_ratio(img),
                 '人物层' if alpha_ratio(img) > 0.2 else '整卡面'))
    if entries:
        print('资源 %d 条：' % len(entries))
        for path in sorted(entries):
            print('  ', path)


# ---------------------------------------------------------------- CLI

def main(argv=None):
    ap = argparse.ArgumentParser(description='卡面资源：一套 5 层 → 10 个资源 → ~mods\\CardFace')
    ap.add_argument('--card', required=True, help='目标卡号')
    ap.add_argument('--from', dest='src', help='模板卡号（用工坊原画里这张卡的整套层）')
    ap.add_argument('--frame', help='本地图目录（f.png / *_l.png / *_.png / *_b.png / *_m.png）')
    ap.add_argument('--out', help='出包目录（默认 ~mods\\CardFace）')
    ap.add_argument('--name', help='容器名（默认 CF<卡号后6位>_P）')
    ap.add_argument('--list', action='store_true', help='只看层，不出包')
    ap.add_argument('--dry-run', action='store_true', help='只组条目，不写盘')
    ap.add_argument('--revert', action='store_true', help='卸载这张卡的卡面')
    args = ap.parse_args(argv)

    card = str(args.card).strip()
    if not card.isdigit():
        ap.error('--card 必须是纯数字卡号')

    if args.revert:
        removed, failed = revert(card, name=args.name, out=args.out)
        for n in removed:
            print('删除', n)
        for n, why in failed:
            print('删除失败', n, why)
        if not removed and not failed:
            print('没装过这张卡的卡面：', short_name(card))
        return 0 if not failed else 1

    if shop_dir() is None and not args.frame:
        ap.error('找不到工坊原画快照（work\\*\\_data\\pc1000\\index\\manifest.json）；'
                 '用 --frame <目录> 给图，或设 EF27_SHOP_SNAPSHOT')

    layer_map = png_layers(args.frame) if args.frame else {}
    if args.frame and not layer_map:
        ap.error('目录里没有可用的 png：%s' % args.frame)
    if args.src:
        got = layers(args.src)
        if not got:
            ap.error('工坊原画里没有模板卡 %s 的层' % args.src)
        for k, img in got.items():
            layer_map.setdefault(k, img)      # --frame 优先，缺的用模板补
    if not layer_map and not args.list:
        layer_map = layers(card)

    if args.list:
        if not layer_map:
            print('%s 在工坊原画里没有层：用 --from <模板卡号> 或 --frame <目录> 指定来源。' % card)
            return 0
        report(card, layer_map)
        return 0

    if not layer_map:
        ap.error('%s 在工坊原画里没有层：用 --from <模板卡号> 或 --frame <目录>' % card)
    lack = missing(layer_map)
    if lack:
        print('缺层：%s —— 自制卡必须是完整 10 个资源，先补齐再出包。' % '、'.join(lack))
        return 2
    entries = items(card, layer_map)
    if args.dry_run:
        report(card, layer_map, entries)
        print('（--dry-run：没有写盘）')
        return 0

    folder = Path(args.out) if args.out else mod_dir()
    print('出包目录：', folder)
    files, entries = pack(card, layer_map, out=folder, name=args.name)
    report(card, layer_map, entries)
    for f in files:
        print('  写入', f.name, f.stat().st_size, 'B')
    if args.out is None:
        print('\n已装进 ~mods\\CardFace：重启游戏后这张卡的大图 / 小图 / 横版都用这套层。')
        print('卸载：python -B work\\ef27-base\\libs\\facepack.py --card %s --revert' % card)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
