# -*- coding: utf-8 -*-
"""卡面系统框合成（移植自 efb27-删卡器 V1.5 的 卡面合成.py，只保留画框部分）。

用途：给"合成预览"套上游戏原生卡框（Epic/Trending 遮罩 + 原生配色渐变 + 底部阴影），
比单纯拉伸 epic.png 更接近游戏内效果。资源直接从删卡器 V1.5 目录读取（只读）。
"""
import json
import os
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.environ.get('EF27_GAME_ROOT') or os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))
_CANDIDATE_RES = [
    os.path.join(HERE, "frames"),          # 共享库里自带卡框素材（打包后也走这条）
    os.path.join(ROOT, "Trians", "efb27-删卡器V1.5.0", "程序", "资源", "卡框"),
    os.path.join(ROOT, "Trians", "efb27-删卡器", "程序", "资源", "卡框"),
]
RES = next((p for p in _CANDIDATE_RES if os.path.isdir(p)), _CANDIDATE_RES[0])

DEFAULT_PALETTE = {"Epic": ("3CDCFF", "B432FF"), "Trending": ("DCAA5F", "8A6A2E"),
                   "Highlight": ("3CDCFF", "B432FF"), "BigTime": ("3CDCFF", "B432FF"),
                   "ShowTime": ("3CDCFF", "B432FF"), "Featured": ("3CDCFF", "B432FF"),
                   "Legendary": ("DCAA5F", "8A6A2E"), "Standard": ("CFCFCF", "979797")}
FALLBACK = ("CFCFCF", "979797")

_cache = {}


def _hex2rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


PALETTE_ROWS = {"0_0_0": "Standard", "1_0_0": "Legendary", "3_0_0": "Trending",
                "4_0_0": "Featured", "5_0_0": "Epic", "6_0_0": "Highlight"}

# 2026-11-29 用户定案：Highlight / ShowTime 的卡框是「上青 → 下紫」渐变。
# 官方 frames/color.json 的 6_0_0 / 6_1_0 是纯紫 B432FF（四角同色），与游戏内不符，这里整体压掉；
# 低精度（colors/palette）与高精度（palette4/palette4_row，按行号取色）两条路径都要生效。
GRADIENT_OVERRIDE = {"Highlight": ("3CDCFF", "B432FF"), "ShowTime": ("3CDCFF", "B432FF")}
GRADIENT_ROWS = {"6_0_0", "6_1_0"}


def _palette_path():
    """优先用我们自己从游戏导出的完整配色表（frames/color.json，47 行），其次作者的 color.json。"""
    own = os.path.join(HERE, "frames", "color.json")
    if os.path.isfile(own):
        return own
    return os.path.join(RES, "color.json")


def _kind_colors():
    """官方配色表缺的卡种补色（frames/kind-colors.json，从游戏内截图取样）。

    目前只有 Featured（4_x 行官方表里没有）；有官方行的卡种一律以官方表为准。
    """
    p = os.path.join(HERE, "frames", "kind-colors.json")
    try:
        raw = json.loads(open(p, encoding="utf-8").read())
    except (OSError, ValueError):
        return {}
    return {k: v for k, v in raw.items()
            if isinstance(v, dict) and v.get("FA_LeftUp") and not k.startswith("_")}


def palette():
    if "pal" in _cache:
        return _cache["pal"]
    out = {}
    try:
        raw = json.loads(open(_palette_path(), encoding="utf-8").read())
        for row, name in PALETTE_ROWS.items():
            if row in raw:
                out[name] = (raw[row]["FA_LeftUp"], raw[row]["FA_RightBottom"])
    except (OSError, ValueError):
        pass
    for name, c in _kind_colors().items():
        out[name] = (c["FA_LeftUp"], c.get("FA_RightBottom") or c["FA_LeftUp"])
    if "Featured" not in out and "Trending" in out:
        out["Featured"] = out["Trending"]       # 精选没有独立行，跟 Trending 同色
    for name, ab in GRADIENT_OVERRIDE.items():  # 6_0_0/6_1_0 官方行是纯紫，按定案改成青紫渐变
        out[name] = ab
    _cache["pal"] = out or dict(DEFAULT_PALETTE)
    return _cache["pal"]


FRAME_BY_TYPE = {"Trending": "trend.png", "Highlight": "highlight.png"}   # 其余卡种用 epic.png


def family(card_type):
    """把「系列-子类」显示名归一到基础系列名：Trending-POTW → Trending。

    卡种名在 v0.7.2 换成了游戏内显示名（Trending-POTW / Epic-BigTime /
    Highlight-ShowTime），而配色调色板与卡框素材仍按基础系列名索引。
    只做「前缀命中已知基础名」的归一，未知值原样返回，不会硬塞成某个系列。
    """
    t = (card_type or "").strip()
    if t in DEFAULT_PALETTE:
        return t
    base = t.split("-", 1)[0].strip()
    return base if base in DEFAULT_PALETTE else t


def colors(card_type):
    key = family(card_type)
    a, b = palette().get(key, DEFAULT_PALETTE.get(key, FALLBACK))
    return _hex2rgb(a), _hex2rgb(b)


def frame_mask(card_type):
    name = FRAME_BY_TYPE.get(family(card_type), "epic.png")
    p = os.path.join(RES, name)
    if not os.path.isfile(p):
        return None
    try:
        return Image.open(p).convert("RGBA")
    except Exception:
        return None


def palette4():
    """color.json 的四角配色（游戏 DT_PlayerCardFrameColor 的子集）。

    游戏里框色是按 UV 对四角做双线性插值（所以 6_0_0 是上青下紫的**纵向**渐变）。
    只有能取到四个角的行才返回；缺字段的行照旧走 colors() 的两色 + R 通道。
    """
    if "pal4" in _cache:
        return _cache["pal4"]
    out = {}
    try:
        raw = json.loads(open(_palette_path(), encoding="utf-8").read())
    except (OSError, ValueError):
        raw = {}
    for row, name in PALETTE_ROWS.items():
        r = raw.get(row) or {}
        try:
            out[name] = {"lu": _hex2rgb(r["FA_LeftUp"]), "ru": _hex2rgb(r["FA_RightUp"]),
                         "lb": _hex2rgb(r["FA_LeftBottom"]), "rb": _hex2rgb(r["FA_RightBottom"])}
        except (KeyError, TypeError, ValueError):
            pass
    for name, c in _kind_colors().items():
        out[name] = {"lu": _hex2rgb(c["FA_LeftUp"]), "ru": _hex2rgb(c.get("FA_RightUp") or c["FA_LeftUp"]),
                     "lb": _hex2rgb(c.get("FA_LeftBottom") or c["FA_LeftUp"]),
                     "rb": _hex2rgb(c.get("FA_RightBottom") or c["FA_LeftUp"])}
    for name, (a, b) in GRADIENT_OVERRIDE.items():   # 上青下紫（四角压平：上两角同色、下两角同色）
        out[name] = {"lu": _hex2rgb(a), "ru": _hex2rgb(a),
                     "lb": _hex2rgb(b), "rb": _hex2rgb(b)}
    _cache["pal4"] = out
    return out


def palette4_row(row):
    """取某一行（如 `3_0_3`）的四角配色；没有该行返回 None。"""
    if not row:
        return None
    if ("pal4row", row) in _cache:
        return _cache[("pal4row", row)]
    if row in GRADIENT_ROWS:              # 6_0_0 / 6_1_0：官方表是纯紫，按定案改成青紫渐变
        a, b = GRADIENT_OVERRIDE["Highlight"]
        out = {"lu": _hex2rgb(a), "ru": _hex2rgb(a), "lb": _hex2rgb(b), "rb": _hex2rgb(b)}
        _cache[("pal4row", row)] = out
        return out
    out = None
    try:
        raw = json.loads(open(_palette_path(), encoding="utf-8").read())
        r = raw.get(row) or {}
        out = {"lu": _hex2rgb(r["FA_LeftUp"]), "ru": _hex2rgb(r["FA_RightUp"]),
               "lb": _hex2rgb(r["FA_LeftBottom"]), "rb": _hex2rgb(r["FA_RightBottom"])}
    except (OSError, ValueError, KeyError, TypeError):
        out = None
    _cache[("pal4row", row)] = out
    return out


def promo_colors():
    """促销版本（欧冠/赛季限定）卡框色：`frames/promo-colors.json`，键 `<子类>_<agent>`。

    官方 47 行配色表里同一子类只有一行可用（变体位 0），而游戏里欧冠版 POTW 是紫、
    某期 POTM 是柠檬绿——实测取样后按「子类_agent」记在这里，比猜变体位可靠。
    """
    p = os.path.join(HERE, "frames", "promo-colors.json")
    try:
        raw = json.loads(open(p, encoding="utf-8").read())
    except (OSError, ValueError):
        return {}
    return {k: v for k, v in raw.items() if isinstance(v, str) and not k.startswith("_")}


def promo_color(style, agent):
    """按 (设计族低 nibble, agent) 取促销版卡框色；没有就 None。"""
    try:
        key = "%d_%d" % (int(style) & 0xF, int(agent))
    except (TypeError, ValueError):
        return None
    hexv = promo_colors().get(key)
    if not hexv:
        return None
    try:
        return _hex2rgb(hexv)
    except (TypeError, ValueError, IndexError):
        return None


def _tint_mask(fm, size, card_type, row=None, flat=None):
    """把一张**遮罩**按卡种配色染成彩色框（四角双线性 + 蒙版明暗调制）。

    竖版 `frame_overlay()` 和横版 `land_frame_overlay()` 共用这段，别各写一份。
    """
    w, h = size
    fm = fm.resize(size, Image.LANCZOS)
    src = list(fm.getdata())
    p4 = None
    if flat:
        p4 = {"lu": tuple(flat), "ru": tuple(flat), "lb": tuple(flat), "rb": tuple(flat)}
    p4 = p4 or palette4_row(row) or palette4().get(family(card_type))
    ca, cb = colors(card_type)
    data = []
    i = 0
    for y in range(h):
        v = y / (h - 1) if h > 1 else 0.0
        for x in range(w):
            _r, _g, _b, al = src[i]
            i += 1
            if al == 0:
                data.append((0, 0, 0, 0))
            elif p4:
                # 四角双线性：和游戏一样按 UV 取色；再用蒙版自身的明暗做调制，
                # 否则整圈会被填成一块纯色（真实框的花纹/高光全在蒙版 RGB 里）
                u = x / (w - 1) if w > 1 else 0.0
                lu, ru, lb, rb = p4["lu"], p4["ru"], p4["lb"], p4["rb"]
                lum = (_r * 299 + _g * 587 + _b * 114) // 1000
                k = lum / 255.0
                data.append((
                    int(((1 - u) * (1 - v) * lu[0] + u * (1 - v) * ru[0] + (1 - u) * v * lb[0] + u * v * rb[0]) * k),
                    int(((1 - u) * (1 - v) * lu[1] + u * (1 - v) * ru[1] + (1 - u) * v * lb[1] + u * v * rb[1]) * k),
                    int(((1 - u) * (1 - v) * lu[2] + u * (1 - v) * ru[2] + (1 - u) * v * lb[2] + u * v * rb[2]) * k),
                    al))
            else:
                # 没有四角数据的卡种：按 UV 做纵向渐变（上=ca，下=cb）。
                data.append((int(ca[0] + (cb[0] - ca[0]) * v),
                             int(ca[1] + (cb[1] - ca[1]) * v),
                             int(ca[2] + (cb[2] - ca[2]) * v), al))
    out = Image.new("RGBA", size, (0, 0, 0, 0))
    out.putdata(data)
    return out


def frame_overlay(card_type, size, row=None, boosters=True, flat=None):
    """返回指定尺寸的彩色卡框（原生配色渐变 + 遮罩）；row 指定配色表行时优先用它。

    `boosters=False` 时把底部中央那块「增能槽梯形突起」抠掉（240×340 下 y 286~330、x 40~200）。
    `flat=(r,g,b)` 时整框用这一种颜色（促销版覆盖用，如欧冠紫 / 柠檬绿）。
    """
    key = ("frame", str(card_type), tuple(size), row, bool(boosters), tuple(flat) if flat else None)
    if key in _cache:
        return _cache[key]
    fm = frame_mask(card_type)
    if fm is None:
        _cache[key] = None
        return None
    w, h = size
    fm = fm.resize(size, Image.LANCZOS)
    if not boosters:
        sx, sy = w / 240.0, h / 340.0
        box = (int(40 * sx), int(286 * sy), int(200 * sx), int(330 * sy))
        ImageDraw.Draw(fm).rectangle(box, fill=(0, 0, 0, 0))
    out = _tint_mask(fm, size, card_type, row, flat)
    _cache[key] = out
    return out


# ---------------------------------------------------------------- 横版卡框（MiniCard）
#
# 2026-11-29 导出：横版有自己的框纹理（不是竖版 `T_PlayerCardFrame*`，尺寸也不同）——
#   `effect/PlayerCard/Textures/T_MiniCardFrame{Epic,Highlight,Trend}` 180×120，
#   `T_MiniCardPlayerImageMask` 180×120（**bbox 正好 (64,4)-(176,116)**，印证人像方框 112×112），
#   `MiniCard_Blank` 180×120 全不透明，`MiniCard_Void_Frame` 180×120（空卡用）。
# 黑块（增能底板）外面的花纹就在这三张框蒙版里；染色沿用同一套 47 行配色表。
LAND_FRAME_FILES = {"Epic": "frame_epic.png", "Highlight": "frame_highlight.png",
                    "Trend": "frame_trend.png"}
LAND_FRAME_DIR = os.path.join(HERE, "frames", "minicard")


def land_frame_mask(card_type, boosters=True):
    """横版框蒙版。

    - `boosters=True`（卡上有非零增能位）→ `T_MiniCardFrame{Epic,Highlight,Trend}`，并把
      **纯绿 `(0,255,0)` 色键抠成透明**——那块就是增能底板开口（epic 1,173 px / highlight 686 px，
      bbox 约 (32,95)-(147,119)），抠掉后 `plate_mini` 才露出来。
    - `boosters=False` → 原生 `MiniCard_Void_Frame`（180×120，没有色键、没有底板开口的"空卡"框）。

    2026-11-29 用户口径：`MiniCardFrame` 与 `plate_mini` **绑定出现**，两者都遵守增能语义。
    """
    if not boosters:
        p = os.path.join(LAND_FRAME_DIR, "void_frame.png")
        if not os.path.isfile(p):
            return None
        try:
            return Image.open(p).convert("RGBA")
        except Exception:                  # noqa: BLE001
            return None
    fam = family(card_type)
    if fam in ("Highlight", "Featured"):
        key = "Highlight"
    elif fam == "Trending":
        key = "Trend"
    else:
        key = "Epic"
    p = os.path.join(LAND_FRAME_DIR, LAND_FRAME_FILES[key])
    if not os.path.isfile(p):
        return None
    try:
        im = Image.open(p).convert("RGBA")
    except Exception:                      # noqa: BLE001
        return None
    px = im.load()
    for y in range(im.height):
        for x in range(im.width):
            r, g, b, a = px[x, y]
            if a and g > 240 and r < 20 and b < 20:     # 色键（0,255,0）
                px[x, y] = (0, 0, 0, 0)
    return im


def land_frame_overlay(card_type, size=None, row=None, flat=None, boosters=True):
    """横版彩色卡框（`T_MiniCardFrame*` / `MiniCard_Void_Frame` + 同一套配色表）。

    **和增能底板绑定**（用户 2026-11-29 定）：有增能 → 带开口的框 + `plate_mini`；
    没有增能 → 换 `MiniCard_Void_Frame`（无开口），底板也不铺。
    """
    size = tuple(size or (180, 120))
    key = ("landframe", str(card_type), size, row, tuple(flat) if flat else None, bool(boosters))
    if key in _cache:
        return _cache[key]
    fm = land_frame_mask(card_type, boosters=boosters)
    if fm is None:
        _cache[key] = None
        return None
    out = _tint_mask(fm, size, card_type, row, flat)
    _cache[key] = out
    return out


def shade_layer(size):
    """底部渐暗，模拟游戏里名字条区域的阴影。"""
    key = ("shade", tuple(size))
    if key in _cache:
        return _cache[key]
    w, h = size
    sh = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(sh)
    for y in range(h):
        t = max(0.0, (y - h * 0.45) / (h * 0.55))
        d.line((0, y, w, y), fill=(0, 0, 0, int(120 * t)))
    _cache[key] = sh
    return sh


def decorate(art, card_type, size=(240, 340), row=None, boosters=True, flat=None):
    """把合成图裁/缩到卡面尺寸，叠阴影 + 系统卡框，返回 240x340 的预览图。

    `boosters=False`：这张卡没有增能槽 → 卡框下方那块梯形突起不画（用户 2026-11-28）。
    `flat`：促销版卡框色（如欧冠紫），见 `promo_color()`。
    """
    w, h = size
    img = Image.new("RGBA", size, (0, 0, 0, 0))
    if art is not None:
        img.alpha_composite(art.convert("RGBA").resize(size, Image.LANCZOS))
    img.alpha_composite(shade_layer(size))
    ov = frame_overlay(card_type, size, row, boosters=boosters, flat=flat)
    if ov is not None:
        img.alpha_composite(ov)
    return img

_FONT_DIR = "C:\\Windows\\Fonts"
_GAME_FONT_DIR = os.path.join(HERE, "frames", "fonts")
_fonts = {}

def _font(name, size):
    key = (name, size)
    if key in _fonts:
        return _fonts[key]
    from PIL import ImageFont
    # 优先用游戏原字体（从 UI/Font 导出）；找不到再退回系统字体。
    # 2026-11-29：显式给 .otf/.ttf 文件名时**按名字取**——官方控件表把 OVR 的
    # `HeadlineBold` 映射到 `eFootballStencil-Regular.otf`（不是 Sans），以前一律被
    # bold 判断改写成 Sans，OVR 字体因此不对（标题化的窄体数字变成了普通无衬线）。
    cands = []
    low = name.lower()
    if low.endswith(('.otf', '.ttf')):
        cands.append(os.path.join(_GAME_FONT_DIR, os.path.basename(name)))
    bold = ('bd' in low) or ('bold' in low)
    cands.append(os.path.join(_GAME_FONT_DIR, "eFootballSans-Bold.otf" if bold
                              else "eFootballSans-Regular.otf"))
    cands += [os.path.join(_FONT_DIR, name), os.path.join(_FONT_DIR, "msyhbd.ttc"),
              os.path.join(_FONT_DIR, "arialbd.ttf")]
    for f in cands:
        if os.path.isfile(f):
            try:
                _fonts[key] = ImageFont.truetype(f, size)
                return _fonts[key]
            except OSError:
                pass
    _fonts[key] = ImageFont.load_default()
    return _fonts[key]

BADGE_PATH = os.path.join(HERE, "logs", "badge.png")

def _badge(px):
    key = ("badge", px)
    if key in _cache:
        return _cache[key]
    try:
        im = Image.open(BADGE_PATH).convert("RGBA").resize((px, px), Image.LANCZOS)
    except Exception:
        im = None
    _cache[key] = im
    return im

def _vertical_text(text, font, fill):
    """把文字旋转 90°（竖排，字母旋转），返回 RGBA 图。"""
    from PIL import Image as _I, ImageDraw as _D
    if not text:
        return None
    tmp = _I.new("RGBA", (4, 4), (0, 0, 0, 0))
    d = _D.Draw(tmp)
    box = d.textbbox((0, 0), text, font=font)
    tw, th = box[2] - box[0], box[3] - box[1]
    img = _I.new("RGBA", (tw + 8, th + 8), (0, 0, 0, 0))
    _D.Draw(img).text((4 - box[0], 4 - box[1]), text, font=font, fill=fill)
    return img.rotate(90, expand=True, resample=_I.BICUBIC).transpose(_I.ROTATE_180)


def _name_state(card_type):
    """卡种 → kind state（名字朝向）：0/1/5 横排、3 斜 -10°、4 竖 90°。

    取值按官方 `native_dispatch.kind_states`（Standard 0 / Legendary 1 / Trending 3 /
    Featured 4 / Epic 1 / Highlight 4），BigTime 单独 5。**精选是 4 = 竖排**
    （2026-11-28 用户游戏内确认：精选卡名字竖写；之前错当成了 1 横排）。
    """
    t = family(card_type)
    low = (card_type or "").lower()
    if t == "Epic" and "bigtime" in low.replace("-", ""):
        return 5
    return {"Standard": 0, "Legendary": 1, "Trending": 3, "Featured": 4,
            "Epic": 1, "Highlight": 4}.get(t, 1)


# 官方控件布局：data\studio\pc-source\pc-card-widgets.json 的 metadata.widgets（画布 240×339）
_CARD_WIDGETS = {
    "overall": (9, -8, 69, 67, 35),
    "position": (9, 43, 69, 37, 19),
    "emblem": (18, 81, 50, 50, None),
    "logo": (194, 293, 36, 36, None),
    "name0": (10, 244, 220, 40, 20, 0, "center"),
    "name1": (10, 230, 220, 40, 20, 0, "center"),
    "name2": (10, 230, 220, 40, 20, 0, "center"),
    "name3": (18, 265, 210, 35, 18, -10, "left"),
    "name4": (63, 137, 152, 35, 18, 90, "left"),
    "name5": (10, 230, 220, 40, 20, 0, "center"),
}
_BASE_H = 339.0

# 官方 `PlayerType_3_Booster` / `PlayerType_3_BoosterNone` 的 Text_PlayerName_3 都是
# Translation (2, -32)。2026-11-29 用户改了判据：Trending 系列**只看两件事**——
#   `agent >= 340`（`trending_new_asset_threshold`，新资源期次）**或** 带增能 → 抬 -32；
#   两者都不满足 → 不抬。(0,0)。旧的「POTM/POTW 无增能不抬、POTS/POTD 无增能仍抬」按子类分的规则**作废**。
NAME_SHIFT = -32
NAME_DX = 2
TRENDING_NEW_ASSET_AGENT = 340


def _agent_of(card_id):
    """卡号 → agent（位域 [28,12]）；拿不到就返回 None。"""
    try:
        return (int(card_id) >> 28) & 0xFFF
    except (TypeError, ValueError):
        return None


def _name_shift(card_type, has_booster=True, agent=None):
    """Trending 名字上移（240×339 单位）：**agent ≥ 340 或带增能** → -32，否则 0。"""
    if family(card_type) != "Trending":
        return 0
    if has_booster:
        return NAME_SHIFT
    if agent is not None and agent >= TRENDING_NEW_ASSET_AGENT:
        return NAME_SHIFT
    return 0


def _has_booster(card, boosters=True):
    """这张卡有没有增能槽：优先用 row 里的 `boosters`（有非零增能），没有就退回调用方传的标志。"""
    hb = (card or {}).get("boosters")
    return bool(boosters if hb is None else hb)


def _px(size_units, h):
    """官方 size 单位 → PIL 字号（按 OVR=35 对应 0.145h 标定）。"""
    return max(7, int(round(size_units * h * 0.145 / 35.0)))


def decorate_card(art, card_type, size=(240, 340), card=None, row=None, boosters=True, flat=None,
                  card_id=None):
    """大图官方布局：坐标全部取自 pc-card-widgets.json 的控件表；
    名字朝向按卡种 kind state 选（横 / 斜 -10° / 竖 90°）。
    `card_id`（或 `card` 里的 `card_id`/`id`）只用来算 agent → Trending 名字是否抬 -32。"""
    img = decorate(art, card_type, size, row, boosters=boosters, flat=flat)
    w, h = size
    sy = h / _BASE_H
    from PIL import Image as _I
    from PIL import ImageDraw
    d = ImageDraw.Draw(img)

    def box(name):
        x, y, bw, bh = _CARD_WIDGETS[name][:4]
        return int(x * w / 240.0), int(y * sy), int(bw * w / 240.0), int(bh * sy)

    if card:
        ovr = str(card.get("ovr") or "")
        if ovr:
            x, y, bw, bh = box("overall")
            d.text((x + bw / 2.0, y + bh / 2.0), ovr, anchor="mm",
                   font=_font("eFootballStencil-Regular.otf", _px(35, h)),
                   fill=(255, 255, 255, 255))
        pos = (card.get("position") or "").strip()
        if pos:
            x, y, bw, bh = box("position")
            d.text((x + bw / 2.0, y + bh / 2.0), pos[:3], anchor="mm",
                   font=_font("msyhbd.ttc", _px(19, h)), fill=(255, 255, 255, 240))

    x, y, bw, bh = box("emblem")
    badge = _badge(bw)
    if badge is not None:
        img.alpha_composite(badge, (x, y))

    name = (card or {}).get("name") or ""
    state = _name_state(card_type)
    nx, ny, nw, nh, nsize, angle, align = _CARD_WIDGETS["name%d" % state]
    nx, ny = int(nx * w / 240.0), int(ny * sy)
    nw, nh = int(nw * w / 240.0), int(nh * sy)
    shift = _name_shift(card_type, _has_booster(card, boosters),
                        _agent_of(card_id or (card or {}).get("card_id") or (card or {}).get("id")))
    if shift:
        nx += int(NAME_DX * w / 240.0)
    ny += int(shift * sy)
    if name:
        fs = _px(nsize, h)
        if angle == 90:
            top = int(_CARD_WIDGETS["emblem"][1] * sy) + int(_CARD_WIDGETS["emblem"][3] * w / 240.0) + 2
            bottom = int(0.80 * h) - 2
            avail = max(20, bottom - top)
            while fs > 7 and len(name) * fs * 0.56 > avail:
                fs -= 1
            vt = _vertical_text(name, _font("msyhbd.ttc", fs), (255, 255, 255, 255))
            if vt is not None:
                badge_cx = int((_CARD_WIDGETS["emblem"][0] + _CARD_WIDGETS["emblem"][2] / 2.0) * w / 240.0)
                img.alpha_composite(vt, (badge_cx - vt.width // 2, top))
        elif angle:
            font = _font("msyhbd.ttc", fs)
            tmp = _I.new("RGBA", (max(4, nw), max(4, nh)), (0, 0, 0, 0))
            # 和横排/日期角标一样：文字在控件框里**垂直居中**（Text_Date 用中心 228 对到 f09，
            # 证明 UMG 这一套是按框中心排的），不是贴框顶。
            ImageDraw.Draw(tmp).text((2, nh / 2), name, font=font, anchor="lm",
                                     fill=(255, 255, 255, 255))
            rot = tmp.rotate(-angle, expand=True, resample=_I.BICUBIC)
            # 官方 pivot = (0.5, 0.5)：文字绕 210×35 框的中心转 -10°，**框左上角仍在 (nx, ny)**。
            # 直接贴 rot 的左上角会把框往左下挪 (rot.size - 框)/2（240 下约 -1.5,+18 px），
            # 加上漏掉的 Translation x=+2，名字整体偏低偏左——「和预留名字框差一点」的根因（2026-11-28）。
            img.alpha_composite(rot, (nx + nw // 2 - rot.width // 2,
                                      ny + nh // 2 - rot.height // 2))
        else:
            font = _font("msyhbd.ttc", fs)
            if align == "center":
                d.text((nx + nw / 2.0, ny + nh / 2.0), name, anchor="mm", font=font,
                       fill=(255, 255, 255, 255))
            else:
                d.text((nx, ny + nh / 2.0), name, anchor="lm", font=font,
                       fill=(255, 255, 255, 255))
    return img


def decorate_standard(art, card_type, size=(240, 340), card=None):
    """普卡（Standard）版式：固定底 + 右上方形照片框 + 中间名字条 + 底部星级。

    照片框由调用方先贴进 art；这里只画框、OVR/位置、队徽、名字条与名字。
    """
    img = decorate(art, card_type, size, '0_0_0', boosters=False)   # 普卡没有那圈增能槽突起
    w, h = size
    from PIL import ImageDraw
    d = ImageDraw.Draw(img)
    if card:
        ovr = str(card.get("ovr") or "")
        ovr_font = _font("msyhbd.ttc", max(10, int(0.145 * h)))
        box = d.textbbox((0, 0), ovr or "0", font=ovr_font)
        ow = box[2] - box[0]
        cx = int(0.068 * w) + ow // 2          # 左列统一中心线 = 数值的中心
        if ovr:
            d.text((int(0.068 * w), int(0.018 * h)), ovr,
                   font=ovr_font, fill=(255, 255, 255, 255))
        pos = (card.get("position") or "").strip()
        if pos:
            pfont = _font("msyhbd.ttc", max(8, int(0.062 * h)))
            pw = d.textbbox((0, 0), pos[:3], font=pfont)[2]
            d.text((cx - pw // 2, int(0.195 * h)), pos[:3],
                   font=pfont, fill=(255, 255, 255, 240))
    else:
        cx = int(0.11 * w)
    bw = max(10, int(0.16 * w))
    badge = _badge(bw)
    if badge is not None:
        img.alpha_composite(badge, (cx - bw // 2, int(0.285 * h)))
    if card:
        name = (card.get("name") or "")[:24]
        if name:
            bar = (int(0.055 * w), int(0.575 * h), int(0.945 * w), int(0.700 * h))
            d.rounded_rectangle(bar, radius=int(0.03 * h), fill=(16, 20, 32, 200))
            font = _font("msyhbd.ttc", max(9, int(0.072 * h)))
            box = d.textbbox((0, 0), name, font=font)
            tw, th = box[2] - box[0], box[3] - box[1]
            d.text(((w - tw) / 2, bar[1] + (bar[3] - bar[1] - th) / 2 - box[1]), name,
                   font=font, fill=(255, 255, 255, 255))
    return img


LAND = (180, 120)               # 横版卡画布 = 官方原生尺寸（与 preview.LAND 同步）
# 横版布局：**按用户 2026-11-29 给的游戏内参考图（190×126）量出来的**，换算到 180×120 空间。
# 每项都是绝对值（不是比例），换画布按 sx = w/180、sy = h/120 缩放。
LAND_OVR = (33.0, 26.0, 37.0)           # 中心 x, anchor y('mm'), 字号（x=队徽中轴 16+34/2=33；字号 = 46x0.8 ≈ 37，2026-11-29 用户改）
LAND_POS = (33.0, 52.0, 17.0)           # 中心 x, anchor y('mm'), 字号（同样以队徽中轴 x=33 对齐）
LAND_BADGE = (16.0, 72.0, 34.0)         # 左上 x, y, 边长（队徽实测 bbox x17..52 / y76..112 → 180 空间）
LAND_PLATE = (57.0, 91.0, 64.0, 21.0)   # 增能底板（兜底圆角板）：左上 x, y, w, h
LAND_PLATE_BOX = (53, 92, 127, 120)       # 原生底板纹理 MiniCard_Void_Base_Plate_Booster 的 alpha 范围（抠框用）
LAND_PLATE_FILL = (0, 0, 0, 235)
LAND_PLATE_EDGE = (69, 47, 111, 255)    # 参考图底板上缘色（紫，跟卡框同色系）
LAND_SLOT = 13.0                        # 单格图标边长（实测 ~14px @190 → 13 @180）
LAND_SLOTS = ((70.0, 97.0, LAND_SLOT, LAND_SLOT),
              (95.0, 97.0, LAND_SLOT, LAND_SLOT))   # 两格左上+尺寸（实测图标 x74..88 / x100..114）
LAND_SINGLE_DX = 12.5                   # 只有 1 格时的右移量（≈ 两格间距 25 的一半）


_PLATE_MINI = {}


def _mini_plate(size):
    """横版增能底板：原生 `MiniCard_Void_Base_Plate_Booster`（180×120，(53,92)-(127,120) 那块）。"""
    key = tuple(size)
    if key in _PLATE_MINI:
        return _PLATE_MINI[key]
    p = os.path.join(HERE, "frames", "boosters", "plate_mini_180.png")
    im = None
    if os.path.isfile(p):
        try:
            im = Image.open(p).convert("RGBA")
            if im.size != key:
                im = im.resize(key, Image.LANCZOS)
        except Exception:                  # noqa: BLE001
            im = None
    _PLATE_MINI[key] = im
    return im

def decorate_land(art, card_type=None, size=LAND, card=None, frame=None, badge=None,
                  boosters=False, overlay=None):
    """横版列表卡布局（画布 = 官方 180×120，1:1）。

    坐标全部是 **180×120 空间里的绝对值**（`LAND_OVR`/`LAND_POS`/`LAND_BADGE`/`LAND_PLATE`），
    2026-11-29 按用户给的游戏内参考图量取；画布变了按 `sx=w/180`、`sy=h/120` 缩放。
    增能：`boosters=True`（= 这张卡有非零增能位）才画底板；图标由调用方用
    `render.draw_boosters(..., slots=LAND_SLOTS, unit=(180,120), single_dx=LAND_SINGLE_DX)` 叠。
    格数/配色一律用 §3.8 那套（`booster_ids` 非零个数=格数、id→图标、`136`=empty），**不在这里另写**。

    **不套 240×340 的卡框蒙版**：横版框是 `m06`（180×120 设计级纹理），由
    `preview.land_preview()` 先叠好再进来。
    """
    w, h = size
    sx, sy = w / 180.0, h / 120.0
    img = Image.new("RGBA", size, (0, 0, 0, 0))
    if art is not None:
        img.alpha_composite(art.convert("RGBA").resize(size, Image.LANCZOS))
    if frame is not None:
        im = frame if isinstance(frame, Image.Image) else Image.open(str(frame))
        img.alpha_composite(im.convert("RGBA").resize(size, Image.LANCZOS))
    if boosters:                       # 增能底板：没有非零位就不画
        plate = _mini_plate(size)
        if plate is not None:          # 原生纹理 `MiniCard_Void_Base_Plate_Booster`
            img.alpha_composite(plate)
        else:                          # 缺文件才退回画的圆角板（保底，不是正式效果）
            x, y, pw, ph = LAND_PLATE
            ImageDraw.Draw(img).rounded_rectangle(
                (x * sx, y * sy, (x + pw) * sx, (y + ph) * sy),
                radius=max(2, int(round(5 * sx))), fill=LAND_PLATE_FILL,
                outline=LAND_PLATE_EDGE, width=max(1, int(round(1 * sx))))
    if overlay is not None:            # 横版彩色卡框（含底板外面的花纹）：底板之上、文字之下
        img.alpha_composite(overlay)
    if card:
        d = ImageDraw.Draw(img)
        # OVR：官方控件表 `Text_Overall` 的字体是 HeadlineBold = eFootballStencil-Regular，
        # 带 1px 黑描边（OutlineColor 黑 30% 透明），这里照这个画。
        ovr = str(card.get("ovr") or "")
        if ovr:
            x, ay, fs = LAND_OVR
            d.text((x * sx, ay * sy), ovr, anchor="mm",
                   font=_font("eFootballStencil-Regular.otf", max(9, int(round(fs * sy)))),
                   fill=(255, 255, 255, 255),
                   stroke_width=max(1, int(round(1 * sx))), stroke_fill=(0, 0, 0, 90))
        pos = (card.get("position") or "").strip()
        if pos:
            x, ay, fs = LAND_POS
            d.text((x * sx, ay * sy), pos[:3], anchor="mm",
                   font=_font("msyhbd.ttc", max(7, int(round(fs * sy)))),
                   fill=(255, 255, 255, 240),
                   stroke_width=max(1, int(round(1 * sx))), stroke_fill=(0, 0, 0, 90))
    bw = max(10, int(round(LAND_BADGE[2] * sx)))
    if badge is None and card:
        badge = _badge(bw)
    if badge is not None:
        if badge.size != (bw, bw):
            badge = badge.resize((bw, bw), Image.LANCZOS)
        img.alpha_composite(badge, (int(round(LAND_BADGE[0] * sx)),
                                    int(round(LAND_BADGE[1] * sy))))
    return img