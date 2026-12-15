# -*- coding: utf-8 -*-
"""自制卡预览提速 + 显示工坊原画：

- 从工坊容器快照（`_data\\pc1000\\original\\PCWorkshop_Portraits_P.ucas` + `index\\*`）按块读立绘，
  和加卡器 `workshop_art.py` 同一套格式（BGRA + 尾部宽高）；读不到再退回 cue4parse。
- 结果按卡缓存；`compare()` 按（卡号 + 图片路径/mtime）缓存，拖拽不会重复解码。
"""
from pathlib import Path

import redraw_common  # noqa: F401  先设 sys.path / ROOT

from PIL import Image, ImageOps

CONTENT = 'PesConsole/Content/Assets/ui/Data/Thumbnail/Player/'
SIZES = {'_': (180, 180), '_b': (180, 180), '_m': (180, 180), '_l': (512, 736), 'f': (512, 512)}
TEMPLATE = {'_': 'portrait_small', '_b': 'portrait_small', '_m': 'portrait_small',
            '_l': 'portrait_large', 'f': 'portrait_large'}
ORDER = ('f', '_l', '_', '_b', '_m')
BYTES = ('_', '_b', '_m', '_l', 'f')
WORKSHOP = 'PCWorkshop_Portraits_P'

_ART = {}
_INDEX = {}
_CMP = {}


def is_custom(card_id):
    try:
        return ((int(card_id) >> 28) & 0xFFF) >= 4000
    except (TypeError, ValueError):
        return False


def _suffix(name):
    return 'f' if name == 'f' else name


# ---------------------------------------------------------------- 工坊原画

def _shop_dir():
    here = Path(__file__).resolve().parent
    cands = [
        here / '_data' / 'pc1000',
        Path(redraw_common.HERE) / '_data' / 'pc1000',
        Path(redraw_common.ROOT) / 'work' / 'ef27-card-redraw' / '_data' / 'pc1000',
    ]
    for c in cands:
        if (c / 'index' / 'manifest.json').is_file():
            return c
    return None


def _container():
    d = _shop_dir()
    if d is None:
        return None
    for p in (d / 'original' / (WORKSHOP + '.ucas'),
              Path(redraw_common.ROOT) / 'game' / 'PesConsole' / 'Content' / 'Paks' / '~mods'
              / (WORKSHOP + '.ucas')):
        if p.is_file():
            return p
    return None


def _index():
    key = 'idx'
    if key in _INDEX:
        return _INDEX[key] or None
    import json
    d = _shop_dir()
    if d is None:
        _INDEX[key] = {}
        return None
    try:
        manifest = json.load(open(d / 'index' / 'manifest.json', encoding='utf-8'))['chunk_paths']
        blocks_of = json.load(open(d / 'index' / 'chunk_blocks.json', encoding='utf-8'))
        rows = json.load(open(d / 'index' / 'streams.json', encoding='utf-8'))
        blocks = [(r['offset'], r['clen'], r['ulen']) for r in rows]
    except (OSError, ValueError, KeyError, TypeError):
        _INDEX[key] = {}
        return None
    by_base = {}
    for cid, path in manifest.items():
        by_base.setdefault(path.rsplit('/', 1)[-1], cid)
    _INDEX[key] = {'by_base': by_base, 'blocks_of': blocks_of, 'blocks': blocks}
    return _INDEX[key]


def _payload(fh, cid, idx):
    import zlib
    a, b = idx['blocks_of'][cid]
    parts = []
    for i in range(a, b):
        off, clen, _ulen = idx['blocks'][i]
        fh.seek(off)
        parts.append(zlib.decompress(fh.read(clen)))
    return b''.join(parts)


def _decode(payload):
    import struct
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
    if len(px) != need:
        return None
    buf = bytearray(need)
    buf[0::4] = px[2::4]
    buf[1::4] = px[1::4]
    buf[2::4] = px[0::4]
    buf[3::4] = px[3::4]
    return Image.frombytes('RGBA', (w, h), bytes(buf))


def load_art(card_id, names=None):
    """卡号 -> {'f':IMG, '_l':IMG, '_':IMG}（缺的键没有）。缓存。

    先读工坊容器快照（快，开发目录有）；发行包里没有快照时退回 cue4parse（首张 3~4 s，带缓存）。
    """
    cid = str(card_id)
    if cid in _ART:
        return _ART[cid]
    out = {}
    idx = _index()
    path = _container()
    if idx and path is not None:
        by_base = idx['by_base']
        for key, name in (('_l', '%s_l.uasset' % cid), ('f', '%sf.uasset' % cid),
                          ('_', '%s_.uasset' % cid)):
            chunk = by_base.get(name)
            if not chunk:
                continue
            try:
                with open(path, 'rb') as fh:
                    img = _decode(_payload(fh, chunk, idx))
                if img is not None:
                    out[key] = img
            except Exception:                 # noqa: BLE001
                continue
    # 读不到就留空（占位图），**不要**在这里跑 cue4parse：一张卡 3~4 秒，翻卡会卡死。
    # 工坊容器里没有的卡（比如 card-lab 新造的）本来就没有原画。
    _ART[cid] = out
    return out


def _read_pngs(folder):
    out = {}
    for p in sorted(Path(folder).glob('*.png')):
        name = p.name.lower()
        try:
            if name.endswith('_l.png'):
                out['_l'] = _open(p)
            elif name.endswith('f.png') and not name.endswith('_f.png'):
                out['f'] = _open(p)
            elif name.endswith('_.png'):
                out['_'] = _open(p)
        except OSError:
            continue
    return out


def _cue_art(cid):
    """发行包没有容器快照时的兜底：cue4parse 导这张卡的资源，缓存到 _data\\shop-art。"""
    try:
        import subprocess
        from cardrender import preview as _pv
        from cardrender import cue_env
        out = Path(redraw_common.DATA) / 'shop-art' / cid
        if (out / '.done').is_file():
            return _read_pngs(out)
        exe = Path(_pv.CUE) / 'cue4parse.exe'
        key = _pv._key()
        if not exe.is_file() or not key:
            return {}
        out.mkdir(parents=True, exist_ok=True)
        cmd = [str(exe), '-i', str(Path(redraw_common.ROOT) / 'game'), '-k', key,
               *cue_env.args(), '-p', '*Thumbnail/Player/*%s*' % cid,
               '-o', str(out), '-f', 'png']
        subprocess.run(cmd, cwd=str(_pv.CUE), capture_output=True, text=True,
                       encoding='utf-8', errors='ignore', timeout=300,
                       creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        (out / '.done').write_text('ok', 'utf-8')
        return _read_pngs(out)
    except Exception:                         # noqa: BLE001
        return {}


# ---------------------------------------------------------------- 组合

def _open(src):
    if isinstance(src, Image.Image):
        return src.convert('RGBA')
    return Image.open(str(src)).convert('RGBA')


def _fit(img, size, mode):
    if mode == 'cover':
        return ImageOps.fit(img, size, Image.LANCZOS)
    canvas = Image.new('RGBA', size, (0, 0, 0, 0))
    inner = ImageOps.contain(img, size, Image.LANCZOS)
    canvas.alpha_composite(inner, ((size[0] - inner.width) // 2, (size[1] - inner.height) // 2))
    return canvas


def _sig(images):
    out = []
    for k in ('f', '_l', '_'):
        v = images.get(k)
        if v is None:
            continue
        if isinstance(v, Image.Image):
            out.append((k, 'PIL', id(v)))
        else:
            try:
                st = Path(str(v)).stat()
                out.append((k, str(v), st.st_mtime_ns, st.st_size))
            except OSError:
                out.append((k, str(v)))
    return tuple(out)


def _alpha_ratio(img):
    """全透明像素占比（与加卡器 `_alpha_transparent_ratio` 同一算法）。"""
    a = img.convert('RGBA').getchannel('A').histogram()
    return a[0] / float(sum(a) or 1)


def _kind_of(img):
    """>20% 全透明 = 人物层（抠图），否则 = 整张卡面。与 `addcard.custom_card_layers` 一致。"""
    try:
        return 'person' if _alpha_ratio(_open(img)) > 0.2 else 'face'
    except (OSError, ValueError):
        return 'face'


def _source(images):
    """按 f → `_l` → `_` 的优先级取一张图（与「缺层推导」同序）。"""
    for key in ('f', '_l', '_'):
        if images and images.get(key):
            return key, images[key]
    return None, None


def _apply_layout(img, lay):
    """把 zoom / dx / dy 烘进图里（单位与官方 `layout` 相同：zoom 倍数，dx/dy 目标尺寸上的像素）。

    自制卡的布局不像官方卡那样在 `compose_layers` 里实时算，所以出包和预览都靠这一步落到像素上，
    保证「看到的位置 = 写进容器的位置」。
    """
    if not lay:
        return img
    try:
        zoom = max(0.05, float(lay.get('zoom', 1.0) or 1.0))
        dx = float(lay.get('dx', 0) or 0)
        dy = float(lay.get('dy', 0) or 0)
    except (TypeError, ValueError):
        return img
    if abs(zoom - 1.0) < 1e-3 and abs(dx) < 0.5 and abs(dy) < 0.5:
        return img
    w, h = img.size
    nw, nh = max(1, int(round(w * zoom))), max(1, int(round(h * zoom)))
    scaled = img.resize((nw, nh), Image.LANCZOS)
    canvas = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    canvas.alpha_composite(scaled, (int(round((w - nw) / 2.0 + dx)),
                                    int(round((h - nh) / 2.0 + dy))))
    return canvas


def _layout_canvas(img, size, lay, fit='cover'):
    """原始图 → 目标画布：**先适配再取景**（拖的是原图，不是烘焙后的图）。

    先按 `fit`（cover/contain）把原图铺到目标画布，再叠 zoom / dx / dy 做视野变换
    （dx/dy 是官方 240×340 空间的像素，按目标尺寸换算）。这样拖动时看到的是「原图在窗口里挪动」，
    而不是把已经适配过一次的图再缩一次——之前就是这么双击变形的。
    """
    im = _open(img)
    canvas = _fit(im, tuple(size), fit)
    if not lay:
        return canvas
    try:
        zoom = max(0.05, float(lay.get('zoom', 1.0) or 1.0))
        dx = float(lay.get('dx', 0) or 0)
        dy = float(lay.get('dy', 0) or 0)
    except (TypeError, ValueError):
        return canvas
    if abs(zoom - 1.0) < 1e-3 and abs(dx) < 0.5 and abs(dy) < 0.5:
        return canvas
    return _apply_layout(canvas, {'zoom': zoom,
                                  'dx': dx * size[0] / 240.0,
                                  'dy': dy * size[1] / 340.0})


def derive(images, layout=None):
    """一张图补全 f / `_l` / `_` 三层的目标尺寸（并把当前拖拽/缩放烘进去）。

    整卡面（不透明）用 **cover** 铺满：真实工坊卡的 `_l`(512×736)、`f`(512×512) 都是不透明整卡面，
    contain 会留下透明带；人物层（抠图，透明 >20%）才用 contain，保证人不被裁。
    `layout['_l']` / `layout['_']` 与官方同一套语义（拖动/滚轮改的就是它们）。
    """
    _, src = _source(images)
    kind = 'person' if (src and _kind_of(src) == 'person') else 'face'
    fit = 'contain' if kind == 'person' else 'cover'
    raw = {k: _open(images[k]) for k in ('f', '_l', '_') if images.get(k)}
    if not raw:
        return {}
    base = raw.get('f') or raw.get('_l') or raw.get('_')   # 缺的层一律从**原图**推，不从补过的图再推
    layout = layout or {}
    lay_l = layout.get('_l') or {}
    lay_s = layout.get('_') or {}
    # 每一层都从**原图**出发「先适配再取景」（拖的是原图，不是烘焙后的图）
    out = {'f': _layout_canvas(raw.get('f') or base, SIZES['f'], lay_l, fit),
           '_l': _layout_canvas(raw.get('_l') or base, SIZES['_l'], lay_l, fit)}
    small = raw.get('_') if raw.get('_') is not None else (raw.get('f') or base)
    out['_'] = _layout_canvas(small, SIZES['_'], lay_s, 'cover')
    return out


_DERIVED = {}


def derive_cached(images, layout=None):
    key = (_sig(images), _layout_key(layout))
    hit = _DERIVED.get(key)
    if hit is not None:
        return hit
    val = derive(images, layout)
    if len(_DERIVED) > 8:
        _DERIVED.clear()
    _DERIVED[key] = val
    return val


def _canvas_from(layers, size):
    """f 优先；否则 _l 居中放在深色底上。"""
    if layers.get('f') is not None:
        return _fit(layers['f'], size, 'cover').convert('RGB')
    if layers.get('_l') is not None:
        canvas = Image.new('RGBA', size, (28, 31, 39, 255))
        person = _fit(layers['_l'], size, 'contain')
        canvas.alpha_composite(person, ((size[0] - person.width) // 2,
                                        (size[1] - person.height) // 2))
        return canvas.convert('RGB')
    return _placeholder(size)


def items_for(card_id, images, layout=None):
    from modpack import image_item
    layers = derive(images, layout)
    if not layers:
        raise RuntimeError('至少给一张图（整卡面 f / 立绘 _l / 小图 _）')
    small = _fit(layers['_'], SIZES['_'], 'cover')
    full = {'_': small, '_b': small, '_m': small, '_l': layers['_l'], 'f': layers['f']}
    items = {}
    for suffix in BYTES:
        image = full[suffix]
        for base in ('', 'Variation2022/'):
            path = CONTENT + base + str(card_id) + _suffix(suffix)
            items[path] = image_item(image, TEMPLATE[suffix])
    return items


def make_container(card_id, images, out, name=None, layout=None):
    import build as builder
    from modpack import write_mod
    items = items_for(card_id, images, layout)
    name = name or builder.short_name(card_id)
    folder = Path(out)
    folder.mkdir(parents=True, exist_ok=True)
    for ext in ('.pak', '.utoc', '.ucas'):
        old = folder / (name + ext)
        if old.is_file():
            old.unlink()
    files = write_mod(folder, name, items)
    return files, items


def _placeholder(size):
    from PIL import ImageDraw
    from redraw_common import _placeholder_font
    im = Image.new('RGB', size, (28, 31, 39))
    d = ImageDraw.Draw(im)
    d.text((size[0] // 2, size[1] // 2), '自制卡 · 暂无原画', anchor='mm',
           fill=(150, 156, 172), font=_placeholder_font())
    return im


# ---------------------------------------------------------------- 槽位表（GUI 用）

# 自制卡只有这 3 层直接换，`_b`/`_m` 由 `_` 推导（见 `items_for`）。
_CUSTOM_SLOTS = (
    ('f', '整卡面 f', (512, 512)),
    ('_l', '立绘 _l', (512, 736)),
    ('_', '小图 _', (180, 180)),
)


def slot_map(card_id):
    """自制卡的槽位表 `{名字: slot}`，结构对齐 `layers.slots()`（GUI 只读这几个键）。"""
    out = {}
    for name, label, size in _CUSTOM_SLOTS:
        out[name] = {
            'name': name,
            'label': label,
            'size': size,
            'template': TEMPLATE[name],
            'path': CONTENT + str(card_id) + _suffix(name),
            'present': True,
            'editable': True,
            'reason': '',
        }
    return out


def orig_map(card_id=None, art=None):
    """工坊原画 → 官方 `orig` 槽位：透明 `_l` 当人物层，不透明当整卡面 `f01`。

    映射到官方槽位之后，预览/白边/遮罩/动效全都复用官方那条链（2026-12-11 用户：直接对齐官方卡）。
    """
    art = art if art is not None else load_art(card_id)
    l, f, s = art.get('_l'), art.get('f'), art.get('_')
    if l is not None and _kind_of(l) == 'person':
        out = {'_l': l}
        if s is not None:
            out['_'] = s
        return out
    face = l or f or s          # 整卡面优先用 3:4 的 `_l`（方形 `f` 铺 3:4 卡面会裁掉两边）
    return {'f01': face} if face is not None else {}


def over_map(images):
    """用户图 → 官方 `overrides` 槽位：f→f01、透明 `_l`→`_l`、不透明 `_l`→f01（没有 f 时）、_→_。"""
    images = images or {}
    out = {}
    f, l, s = images.get('f'), images.get('_l'), images.get('_')
    if l:
        if _kind_of(l) == 'person':
            out['_l'] = l
        else:
            out['f01'] = l          # 3:4 整卡面优先（方形 `f` 只兜底）
    if f and 'f01' not in out:
        out['f01'] = f
    if s:
        out['_'] = s
    return out


def _layout_key(layout):
    try:
        return tuple(sorted((k, tuple(sorted(v.items()))) if isinstance(v, dict) else (k, v)
                            for k, v in layout.items()))
    except (AttributeError, TypeError):
        return repr(layout)


def compare(card_id, images, size=(240, 340), layout=None, full=True):
    """(before, after)：**和官方 `preview.compare` 同语义**。

    before = 工坊原画原样（不吃 layout）；after = 用户图替换 + layout（拖动/缩放）——
    以前两侧都吃 layout，所以拖主体时「原版」也跟着动（2026-12-11 用户报）。
    两侧都走 `preview.compose_layers(full=True)`，卡框/OVR/位置/队徽/星级/增能全画。
    """
    key = (int(card_id), size, full, _sig(images), _layout_key(layout))
    hit = _CMP.get(key)
    if hit is not None:
        return hit
    from cardrender import preview
    art = load_art(card_id)
    orig = orig_map(int(card_id), art)
    if full and orig:
        try:
            before = preview.compose_layers(orig, {}, size, card_id=int(card_id),
                                            full=True, date=False)
            after = preview_after(card_id, images, size, layout)
        except Exception:                     # noqa: BLE001  渲染链挂了也不能让预览空白
            before = _canvas_from(art, size) if art else _placeholder(size)
            after = _canvas_from(derive_cached(images), size) if images else before
    else:
        before = _canvas_from(art, size) if art else _placeholder(size)
        after = _canvas_from(derive_cached(images, layout), size) if images else before
    _CMP[key] = (before, after)
    return before, after


def preview_after(card_id, images, size=(240, 340), layout=None):
    """只出「新版」那一栏（拖动时每帧走这里，不跑整张 compare）。

    人物层：官方 `compose_layers` 自带 `layout['_l']`（拖的就是原图）；
    整卡面：先把原图「适配 + 取景」成 f01 画布，再交给 compose（`layout=None`，避免二次变换）。
    """
    from cardrender import preview
    orig = orig_map(int(card_id))
    over = over_map(images)
    lay = layout or {}
    if 'f01' in over:
        over['f01'] = _layout_canvas(over['f01'], size, lay.get('_l'), 'cover')
        target_layout = None
    elif 'f01' in orig:
        orig = dict(orig)
        orig['f01'] = _layout_canvas(orig['f01'], size, lay.get('_l'), 'cover')
        target_layout = None
    else:
        target_layout = layout            # 人物层：官方 compose 自己吃 layout
    return preview.compose_layers(orig, over, size, card_id=int(card_id),
                                  full=True, date=False, layout=target_layout)


def land_preview(images=None, card_id=None, size=None, layout=None):
    """自制卡的横版预览：**和官方卡同一套**（2026-12-11 用户：游戏里也这样，别自己发明）。

    `m01`/`b02` 底 + 右侧 112×112 方框里放 `_`（保比例，不拉伸）+ `m06` 框 + OVR/位置/队徽文字。
    `layout['land']` 拖拽缩放照旧生效；没有 `_` 就退回 `_l`/`f`。
    """
    from cardrender import preview
    src = None
    if images:
        src = images.get('_')
    if src is None and card_id:
        art = load_art(card_id)
        src = art.get('_') or art.get('_l') or art.get('f')
    if card_id is None:
        return None
    return preview.land_preview(int(card_id), src, size=size or preview.LAND, layout=layout)


def small_preview(images, card_id=None, size=(180, 180), layout=None, fill=None):
    """180×180 小图：走官方 `face.small_canvas`（fill 垫底 + 布局）。

    用户图的小图布局已在 `derive` 里烘好；退回工坊原画时在这里实时套 `layout['_']`，
    和官方「没换图也能拖小图」一致。
    """
    from cardrender import face
    lay = (layout or {}).get('_') or {}
    src = derive_cached(images, layout).get('_') if images else None
    if src is not None:
        return face.small_canvas(src, size, fill=fill)
    art = load_art(card_id) if card_id else {}
    src = art.get('_') or art.get('_l') or art.get('f')
    if src is None:
        return None
    return face.small_canvas(src, size, fill=fill, zoom=lay.get('zoom', 1.0),
                             dx=lay.get('dx', 0), dy=lay.get('dy', 0))
