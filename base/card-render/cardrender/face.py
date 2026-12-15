# -*- coding: utf-8 -*-
"""卡面图层画布工具（从原 `work\\ef27-card-redraw\\face.py` 迁移重写）。

四个函数，覆盖预览与出包共用的画布逻辑：

- `bg_canvas(img, size, half=False, feather=36)`  底纹 → 画布（cover；`half=True` 只铺上半张 + 下缘羽化）
- `portrait_canvas(img, size, zoom=1.0, dx=0, dy=0)` 人物大图 → 240×340 透明画布（1.02 倍 + 上移 2.5%）
- `small_canvas(img, size=(180,180), fill=None, zoom=1.0, dx=0, dy=0,
                fill_zoom=1.0, fill_dx=0, fill_dy=0)` 列表小图（可垫底色/底图，背景自己也能缩放平移）
- `prepare(name, value, small_fill=None, layout=None)` 出包/预览共用：按槽位名把输入图变成对应画布
"""
from pathlib import Path

from PIL import Image, ImageDraw

PERSON_SCALE = 1.02          # 游戏里人物层是放大后上移绘制的（按截图量取）
PERSON_LIFT = 0.025          # 底部再抬 2.5%


def _open(obj):
    """路径 / PIL.Image 都接受，统一转 RGBA。"""
    if isinstance(obj, Image.Image):
        return obj.convert('RGBA')
    return Image.open(str(obj)).convert('RGBA')


# ------------------------------------------------------------------ 源图缓存
#
# 拖动预览时同一张人像每帧都要重画一遍：`Image.open` 是**无缓存**的，2048² 的图
# 每帧光是解码+转 RGBA 就要 30 ms，`LANCZOS` 缩到 168 再 76 ms —— 横版拖动
# 一次要 102 ms/帧（2026-11-29 实测）。这里按「路径 + mtime + 大小」缓存一份
# **已解码、已转 RGBA、已预缩到 `max_side`** 的副本，拖动只跟这份小图打交道。
PORTRAIT_MAX = 480          # 横版人像最长边缓存尺寸（112×1.5×3.0 倍缩放 = 504，略有余量）
FILL_MAX = 720              # 小图背景（自选图）最长边
_SRC_CACHE = {}
_SRC_CACHE_MAX = 24


def _fit(size, max_side):
    w, h = size
    k = float(max_side) / float(max(w, h))
    return (max(1, int(round(w * k))), max(1, int(round(h * k))))


def source_image(obj, max_side=PORTRAIT_MAX):
    """路径 / PIL.Image → RGBA，**每条路径只解码一次**（按 mtime+大小判失效）。

    原图比 `max_side` 小就原样返回（不放大）；大图预缩到 `max_side`，
    之后每帧的 LANCZOS 都从这份副本走。出包（`prepare`）同样走它，
    180×180 的成品远小于 480，不会掉画质。
    """
    if isinstance(obj, Image.Image):
        im = obj if obj.mode == 'RGBA' else obj.convert('RGBA')
        if max(im.size) <= max_side:
            return im
        return im.resize(_fit(im.size, max_side), Image.LANCZOS)
    p = str(obj)
    try:
        st = Path(p).stat()
        key = (p, st.st_mtime_ns, st.st_size, int(max_side))
    except OSError:
        return Image.open(p).convert('RGBA')
    hit = _SRC_CACHE.get(key)
    if hit is not None:
        return hit
    im = Image.open(p).convert('RGBA')
    if max(im.size) > max_side:
        im = im.resize(_fit(im.size, max_side), Image.LANCZOS)
    if len(_SRC_CACHE) >= _SRC_CACHE_MAX:
        _SRC_CACHE.clear()
    _SRC_CACHE[key] = im
    return im


def _cover(img, size):
    """等比放大到铺满 size，居中裁切。"""
    W, H = size
    scale = max(W / float(img.width), H / float(img.height))
    w = max(1, int(round(img.width * scale)))
    h = max(1, int(round(img.height * scale)))
    im = img.resize((w, h), Image.LANCZOS)
    canvas = Image.new('RGBA', size, (0, 0, 0, 0))
    canvas.paste(im, ((W - w) // 2, (H - h) // 2))
    return canvas


def bg_canvas(img, size, half=False, feather=36):
    """底纹铺成 `size`。

    - 默认 cover（放大铺满、居中裁切）；
    - `half=True`：只铺上半张——按画布宽度等比缩放后贴顶，下缘 `feather` 像素羽化（POTD 那类 180×120
      底纹只当上半张用时，直接 cover 会把图拉花）。
    """
    img = _open(img)
    W, H = size
    if not half:
        return _cover(img, size)
    w = W
    h = max(1, int(round(img.height * (W / float(img.width)))))
    h = min(h, H)
    im = img.resize((w, h), Image.LANCZOS)
    if feather and h > feather:
        alpha = im.getchannel('A')
        px = alpha.load()
        for y in range(h - feather, h):
            k = (h - y - 1) / float(feather)
            v = int(255 * k)
            for x in range(w):
                old = px[x, y]
                px[x, y] = min(old, v)
        im.putalpha(alpha)
    canvas = Image.new('RGBA', size, (0, 0, 0, 0))
    canvas.paste(im, (0, 0))
    return canvas


def portrait_canvas(img, size, zoom=1.0, dx=0, dy=0):
    """人物大图（`_l`）→ 整卡画布：1.02 倍、底部上移 2.5%，再叠加拖拽微调。"""
    img = _open(img)
    W, H = size
    s = PERSON_SCALE * float(zoom or 1.0)
    # 用**截断**（int）而不是 round：默认 layout（zoom 1）时必须和旧的「原版 `_l`」公式
    # 逐像素一致——2026-11-29 把原版/替换两条分支合成一条，画面不许因此动 1 px。
    pw = max(1, int(W * s))
    ph = max(1, int(H * s))
    im = img.resize((pw, ph), Image.LANCZOS)
    canvas = Image.new('RGBA', size, (0, 0, 0, 0))
    canvas.alpha_composite(im, (int((W - pw) / 2 + (dx or 0)),
                                int(H - ph + PERSON_LIFT * H + (dy or 0))))
    return canvas


def _fill_canvas(fill, size, zoom=1.0, dx=0, dy=0):
    """把小图背景（颜色 / 路径 / PIL.Image）铺成整张 `size`。

    `zoom` 是「Shift+滚轮」的背景缩放，`dx/dy` 是「Shift+拖动」的背景平移：
    - 缩放用「先按 1/z 的目标尺寸 cover、再缩回画布」实现 → 放大不糊，缩小也不会留透明边；
    - 平移时底下先铺一张 1:1 cover 的同一张图，拖动时边缘显示的是图本身，不会露透明缝。
    """
    W, H = size
    if isinstance(fill, tuple):
        rgba = fill if len(fill) == 4 else (fill[0], fill[1], fill[2], 255)
        canvas = Image.new('RGBA', size, rgba)
        return canvas
    src = source_image(fill, FILL_MAX)
    z = max(0.05, float(zoom or 1.0))
    tw = max(1, int(round(W / z)))
    th = max(1, int(round(H / z)))
    im = _cover(src, (tw, th))
    if (tw, th) != (W, H):
        im = im.resize((W, H), Image.LANCZOS)
    canvas = Image.new('RGBA', size, (0, 0, 0, 0))
    if dx or dy:
        canvas.alpha_composite(_cover(src, size))
    canvas.alpha_composite(im, (int(dx or 0), int(dy or 0)))
    return canvas


def small_canvas(img, size=(180, 180), fill=None, zoom=1.0, dx=0, dy=0,
                 fill_zoom=1.0, fill_dx=0, fill_dy=0):
    """列表小图：先垫 `fill`（颜色元组 / 图片路径 / PIL.Image / None=透明），再叠 `_` 头像。

    `fill_zoom/fill_dx/fill_dy` 是背景自己的缩放平移（`preview.small_preview` 从
    `layout['_']` 传进来）；缺了这三个参数会 TypeError，GUI 又会静默吞掉 → 小图一直空白。
    """
    W, H = size
    canvas = Image.new('RGBA', size, (0, 0, 0, 0))
    if fill is not None:
        canvas = _fill_canvas(fill, size, fill_zoom, fill_dx, fill_dy)
    if img is not None:
        im = source_image(img)
        s = float(zoom or 1.0)
        w = max(1, int(round(W * s)))
        h = max(1, int(round(im.height * (w / float(im.width)))))
        im = im.resize((w, h), Image.LANCZOS)
        canvas.alpha_composite(im, (int((W - w) / 2 + (dx or 0)),
                                    int((H - h) / 2 + (dy or 0))))
    return canvas


def prepare(name, value, small_fill=None, layout=None):
    """出包/预览共用：按槽位把输入图变成要写进容器的画布。

    - `f01` / `f09` → 240×340（cover；`half` 只在 m01 场景由调用方自己用 `bg_canvas`）
    - `_l`          → 240×340 透明画布（人物 1.02 倍 + 上移）
    - `_`           → 180×180 列表小图（`small_fill` 垫底）
    """
    lay = layout or {}
    zoom = lay.get('zoom', 1.0)
    dx = lay.get('dx', 0)
    dy = lay.get('dy', 0)
    if name == '_':
        return small_canvas(value, (180, 180), fill=small_fill, zoom=zoom, dx=dx, dy=dy,
                            fill_zoom=lay.get('fill_zoom', 1.0),
                            fill_dx=lay.get('fill_dx', 0),
                            fill_dy=lay.get('fill_dy', 0))
    if name == '_l':
        return portrait_canvas(value, (240, 340), zoom=zoom, dx=dx, dy=dy)
    return bg_canvas(value, (240, 340))
