"""完全渲染：把卡面层合成结果套上游戏卡框 / OVR / 位置 / 队徽 / 竖排名字 / 星级。

跟 `compose_card.draw_text` 的区别：那个只写 OVR + 名字；这里用 `cardface.decorate_card`
（原生卡框遮罩 + 卡种配色渐变 + 底部阴影 + 官方相对坐标），再补星级，尽量贴近游戏内卡面。

注意：卡框/文字/队徽在游戏里是运行时画的（`UiPlayerCard`），这里仍是**仿制**；
队徽素材本地只有巴萨一枚，所以只在这张卡的俱乐部确实是 108(Barcelona) 时才画，
否则跳过，避免"张冠李戴"。
"""
import json
import math
import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
STUDIO = HERE.parents[4]                                        # 开发树：EF27-Studio
ROOT = Path(os.environ.get('EF27_GAME_ROOT') or HERE.parents[3])   # 发行包里 addcard 用 EF27_GAME_ROOT 指到游戏根（cue4parse -i 要用）
sys.path.insert(0, str(HERE))

import cardface  # noqa: E402
import cue_env  # noqa: E402

SAVE = ROOT / 'data' / 'gateway' / 'my-team.sqlite3'
CATALOG = ROOT / 'runtime' / 'root' / 'outputs' / 'reference' / 'catalog.json'
NAMES = ROOT / 'runtime' / 'root' / 'outputs' / 'reference' / 'player_editor_names.json.gz'
CUE = cue_env.cue_dir()
EMBLEMS = Path(os.environ.get('EF27_CARD_EMBLEMS')
               or (STUDIO / 'src' / 'tools' / 'card-redraw' / '_data' / 'cache' / 'emblems'))
WIDGETS = HERE / 'frames' / 'widgets'
BOOSTERS = HERE / 'frames' / 'boosters'
BARCA = '108'

# 日期角标（官方 `Text_Date` 控件）：GUI 里填的字符串，空 = 不画。例 "11 Jan '15"。
# 官方规格：size13 / Bold / center / 1px 描边 rgba(0,0,0,0.3)，只在 GOAT(PlayerType_2) 状态可见；
# 其余卡种游戏是把日期**烘进 `f09` 纹理**（191 张）。坐标/字号是拿 f09 实测标定的（见 draw_date_badge）。
DATE_TEXT = ''

# card_type_code = (卡号 >> 40) & 0xFF → 游戏内显示名（见 ef27-card-types-render）
TYPE_BY_CODE = {
    0x00: 'Standard', 0x10: 'Legendary', 0x30: 'Trending-POTW', 0x31: 'Trending-POTM',
    0x32: 'Trending-POTS', 0x33: 'Trending-POTD', 0x40: 'Featured', 0x50: 'Epic',
    0x51: 'Epic-BigTime', 0x60: 'Highlight', 0x61: 'Highlight-ShowTime',
}

# 卡框配色：2026-11-28 起直接用游戏 DT_PlayerCardFrameColor（47 行，按设计码高 nibble 取行，
# 5_0_0 = 金/绿给 Epic、6_0_0 = 紫给 Highlight），所以不再需要把 BigTime 硬映射成 Legendary。
FRAME_TYPE = {}

DEFAULT_POSITIONS = ['GK', 'CB', 'LB', 'RB', 'DMF', 'CMF', 'LMF', 'RMF',
                     'AMF', 'LWF', 'RWF', 'SS', 'CF']
_positions = None
_cache = {}


def positions():
    """位置代号表：优先官方 catalog.json 的 POSITIONS，退回内置表（顺序一致）。"""
    global _positions
    if _positions is None:
        data = []
        try:
            data = [str(x) for x in (json.loads(CATALOG.read_text('utf-8')).get('POSITIONS') or [])]
        except (OSError, ValueError):
            data = []
        _positions = data or list(DEFAULT_POSITIONS)
    return _positions


def card_type(card_id):
    return TYPE_BY_CODE.get((int(card_id) >> 40) & 0xFF, 'Standard')


_names = None


def name_for_card(card_id):
    """名字兜底：payload 里没有 `player_name` 的卡（Highlight `0x60` 实测为空）。

    表来自作者导出的 `player_editor_names.json.gz`（46,465 条）：先 14 位卡号，再低 28 位。
    """
    global _names
    if _names is None:
        import gzip
        out = {}
        try:
            with gzip.open(NAMES, 'rt', encoding='utf-8') as f:
                for k, v in json.load(f).items():
                    if isinstance(v, list):
                        out[str(k)] = next((a for a in reversed(v) if a), '')
                    else:
                        out[str(k)] = v or ''
        except (OSError, ValueError):
            pass
        _names = out
    try:
        keys = (str(card_id), str(int(card_id) & 0xFFFFFFF))
    except (TypeError, ValueError):
        keys = (str(card_id),)
    for k in keys:
        if _names.get(k):
            return _names[k]
    return ''


def _save_copy():
    """存档的只读副本：**源三件的 (mtime,size) 签名**没变就复用，变了才重拷。

    2026-11-29 体检发现三件事（见 `ef27-card-face` §8.15）：
      · 以前**每张未缓存的卡**都重拷一次 40 MB 存档（GUI 里一卡一次，`.tmp` 里反复写）；
      · 打开用的是 `immutable=1`——它让 SQLite 认为文件永不变化、**完全不读 WAL**
        （实测 main+wal+shm 三件全拷也读不到 WAL 里的行）；存档现在是 WAL 模式，所以真会踩。
        改成 `mode=ro`（副本目录可写，WAL 读得动）；
      · 副本被 `mode=ro` 打开后，SQLite 会在旁边生成 0 字节 `-wal` / `-shm`。签名只认**源**，
        不认副本目录里这些自己生成的边角文件，否则每次都会误判"过期"再重拷一遍。
    """
    tmp = ROOT / '.tmp' / 'render-save.sqlite3'
    tmp.parent.mkdir(parents=True, exist_ok=True)
    sig_path = tmp.with_name(tmp.name + '.sig')
    pairs = [(suf, SAVE.with_name(SAVE.name + suf)) for suf in ('', '-wal', '-shm')]
    sig = []
    for suf, src in pairs:
        try:
            st = src.stat()
            sig.append([suf, st.st_mtime_ns, st.st_size])
        except OSError:
            sig.append([suf, 0, 0])
    try:
        same = tmp.is_file() and json.loads(sig_path.read_text('utf-8')) == sig
    except (OSError, ValueError):
        same = False
    if not same:
        for suf, src in pairs:
            dst = tmp.with_name(tmp.name + suf)
            if src.is_file():
                dst.write_bytes(src.read_bytes())
            elif dst.exists():
                dst.unlink()
        try:
            sig_path.write_text(json.dumps(sig), 'utf-8')
        except OSError:
            pass
    return tmp


def _log_save_error(exc):
    """读存档失败不许静默（以前 `data={}` 一吞，卡面就只是没 OVR/名字/队徽，看不出原因）。

    日志目录 `EF27_LOG_DIR`（卡面重绘在 `redraw_common` 里指到 `_data\\logs`），没设就落 `.tmp`。
    """
    try:
        import datetime
        import traceback
        folder = Path(os.environ.get('EF27_LOG_DIR') or (ROOT / '.tmp'))
        folder.mkdir(parents=True, exist_ok=True)
        with (folder / 'render-save-error.log').open('a', encoding='utf-8') as f:
            f.write('\n[%s] card_row 读存档失败\n'
                    % datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
            f.write(''.join(traceback.format_exception(type(exc), exc, exc.__traceback__)))
    except Exception:                          # noqa: BLE001  记日志本身失败就算了
        pass


def card_row(card_id):
    """存档里这张卡的展示信息（OVR/位置/名字/星级/俱乐部）。只读，按卡缓存。"""
    key = str(card_id)
    if key in _cache:
        return _cache[key]
    row = {'ovr': '', 'position': '', 'name': '', 'stars': 0, 'club': '', 'type': card_type(card_id)}
    ok = True
    try:
        tmp = _save_copy()
        con = sqlite3.connect('file:%s?mode=ro' % tmp.as_posix(), uri=True)
        got = con.execute('select json from gameplayers where id=? order by serial limit 1',
                          (int(card_id),)).fetchone()
        con.close()
        data = json.loads(got[0]) if got else {}
    except Exception as exc:                   # noqa: BLE001
        ok = False                             # 读失败不写缓存，下次还有机会重试
        _log_save_error(exc)
        data = {}
    params = data.get('parameters') or []
    idx = params[0] if params else None
    pos = ''
    if isinstance(idx, int) and 0 <= idx < len(positions()):
        pos = positions()[idx]
    rarity = data.get('default_rarity')
    # 增能槽：initial_booster_id_list 里**有非零项**才画卡框下方那块梯形突起（2026-11-28 游戏内 A/B：
    # 非零个数 = 格数，[0,0,0] 连增能栏都没有）。原来判「有这个键」——每张卡都有键，等于永远为真。
    # 普卡在游戏里没有增能槽，一律不画（用户 2026-11-28）。
    boosters = any(data.get('initial_booster_id_list') or []) and row.get('type') != 'Standard'
    row.update({
        'ovr': data.get('_overall') or '',
        'position': pos,
        'name': data.get('player_name') or data.get('name') or name_for_card(card_id),
        'stars': (int(rarity) + 1) if isinstance(rarity, int) and 1 <= int(rarity) + 1 <= 5 else 0,
        'club': str(data.get('initial_base_team_id') or ''),
        # 国家队卡：`initial_base_team_id` 为 0 / 取不到俱乐部徽，但 `initial_base_national_team_id`
        # 有值（2026-11-28：POTD/BigTime/Highlight 里 club=0 的卡都是这种）。
        'nt': int(data.get('initial_base_national_team_id') or 0),
        'nation': int(data.get('_nation_id') or 0),
        'boosters': boosters,
        'booster_ids': [int(x) for x in (data.get('initial_booster_id_list') or [])],
    })
    if ok:                                     # 读存档失败的那次不缓存，否则整场都是空信息
        _cache[key] = row
    return row


def _star_texture(n):
    """官方星级纹理 `UiPlayerCardInfo_RarityStar_<n>`（n = 亮起颗数 0~5），取最大那张。"""
    from PIL import Image

    folder = HERE / 'frames' / 'stars'
    best = None
    for p in sorted(folder.rglob('UiPlayerCardInfo_RarityStar_%d.png' % int(n))):
        try:
            im = Image.open(p).convert('RGBA')
        except OSError:
            continue
        if best is None or im.width > best.width:
            best = im
    return best


def draw_stars(img, stars, y_ratio=0.915, r_ratio=0.021):
    """底部五星：优先用游戏原生纹理（按亮起颗数选图），没有纹理才退回自绘五角星。

    官方 `ScaleBox_RarityStar` 位置 71,311,98,18（240×339）→ 贴图 105×24 缩放进去。
    """
    if not stars:
        return img
    from PIL import Image, ImageDraw
    w, h = img.size
    tex = _star_texture(min(int(stars), 5))
    if tex is not None:
        bw = int(98 * w / 240.0)
        bh = max(1, int(round(tex.height * bw / float(tex.width))))
        tex = tex.resize((bw, bh), Image.LANCZOS)
        x = int(71 * w / 240.0)
        y = int(311 * h / 339.0)
        img.alpha_composite(tex, (x, max(0, min(y, h - bh))))
        return img
    d = ImageDraw.Draw(img)
    r = max(3, int(r_ratio * h))
    gap = int(r * 2.6)
    total = gap * 4                      # 游戏里永远画 5 颗，没点亮的用灰色
    x = (w - total) // 2
    y = int(y_ratio * h)
    for i in range(5):
        cx = x + i * gap
        pts = []
        for k in range(10):
            ang = -math.pi / 2 + k * math.pi / 5
            rad = r if k % 2 == 0 else r * 0.45
            pts.append((cx + rad * math.cos(ang), y + rad * math.sin(ang)))
        lit = i < stars
        d.polygon(pts, fill=(255, 214, 64, 255) if lit else (110, 110, 112, 255))
    return img


def _aes_key():
    return cue_env.aes_key()


def _cue(pattern, outdir):
    """跑一次 cue4parse 导出（`-f png`）。stdout/stderr 落文件：

    DSH 沙箱下用 `capture_output=True` 会撞命名管道限制（`\\\\.\\pipe\\LOCAL\\dotnet_*` 被拒），
    这里改成写日志文件，既拿到返回码又不占管道。
    """
    key = _aes_key()
    exe = CUE / 'cue4parse.exe'
    if not key or not exe.is_file():
        return False
    outdir.mkdir(parents=True, exist_ok=True)
    log = ROOT / '.tmp' / 'cue-render.log'
    log.parent.mkdir(parents=True, exist_ok=True)
    cmd = [str(exe), '-i', str(ROOT / 'game'), '-k', key, *cue_env.args(),
           '-p', pattern, '-o', str(outdir), '-f', 'png', '-y']
    try:
        with log.open('wb') as fh:
            subprocess.run(cmd, cwd=str(CUE), stdout=fh, stderr=fh, stdin=subprocess.DEVNULL,
                           timeout=180, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    except Exception:                       # noqa: BLE001
        return False
    return True


_missing = set()


def emblem(team_id):
    """导出某支球队的真实队徽（`Symbol/Emblem/e_XXXXXX_r`），按 id 缓存；取不到的 id 记进 `_missing`。"""
    from PIL import Image

    try:
        tid = int(team_id)
    except (TypeError, ValueError):
        return None
    if tid <= 0 or ('club', tid) in _missing:
        return None
    EMBLEMS.mkdir(parents=True, exist_ok=True)
    for suffix in ('_r', '_f'):
        name = 'e_%06d%s' % (tid, suffix)
        path = EMBLEMS / (name + '.png')
        if path.is_file():
            try:
                return Image.open(path).convert('RGBA')
            except OSError:
                pass
        if not _cue('*Symbol/Emblem/%s*' % name, EMBLEMS):
            break
        found = list(EMBLEMS.rglob(name + '.png'))
        if not found:
            continue
        if found[0] != path:
            path.write_bytes(found[0].read_bytes())
        return Image.open(path).convert('RGBA')
    _missing.add(('club', tid))
    return None


NATIONS = HERE / 'nations'


def flag(nation_id):
    """导出某国籍的国旗纹理（`Symbol/Nationality/<3位id>_ll`），按 id 缓存。

    源图是 512×512 的**圆形**徽标（旗面在直径 ~0.86D 的内圆里、外圈一圈灰环）——
    卡面上不要圆形（用户 2026-11-28：国家队队徽位置跟俱乐部一致、直接放国旗）。
    所以这里只负责取原图，摆上去的是 `flag_badge()` 裁出来的 3:2 矩形旗面。
    注意 `Symbol/EmblemNational/en_<队号>_r` 是**国家队队徽**（RFEF 那种盾徽），不是国旗。
    """
    from PIL import Image

    try:
        nid = int(nation_id)
    except (TypeError, ValueError):
        return None
    if nid <= 0 or ('nation', nid) in _missing:
        return None
    NATIONS.mkdir(parents=True, exist_ok=True)
    name = '%03d_ll' % nid
    path = NATIONS / (name + '.png')
    if path.is_file():
        try:
            return Image.open(path).convert('RGBA')
        except OSError:
            pass
    if not _cue('*Symbol/Nationality/%s*' % name, NATIONS):
        return None
    found = [p for p in NATIONS.rglob(name + '.png') if p != path]
    if not found:
        _missing.add(('nation', nid))
        return None
    path.write_bytes(found[0].read_bytes())
    return Image.open(path).convert('RGBA')


_flag_rects = {}


def flag_rect(raw):
    """从圆形国旗纹理里摊出**矩形旗面**（3:2）。

    ｜源图：512×512，正中间是内圆旗面（直径 ≈0.864D），外面一圈灰环（222,222,222）。
    做法：取**整幅内圆宽 × 2/3 高**的 3:2 窗口，左右上下的圆角楔形按「同行向内 3px 的像素」横向补平。
    这样旗面比例、上下色带厚度都对（用户 2026-11-28 卡面截图实测：旗面 45×30、上下红带各约 15% 高、
    外圈细白边约 2px、整体 50×36 落在俱乐部徽位），也不会带出灰环。
    注意：源图本身是**整幅国旗的中间方块裁切**，左右两侧本来就没有，所以摊出来的旗面是「放大版」；
    游戏里那版完整旗面纹理在资源里找不到（`Symbol/Nationality` 只有圆形这一套）。
    """
    from PIL import Image

    key = id(raw)
    if key in _flag_rects:
        return _flag_rects[key]
    arr = np.asarray(raw.convert('RGB'))
    h, w, _ = arr.shape
    d = min(w, h)
    inner = d * 0.864                      # 内圆直径（去掉灰环）
    r = inner / 2.0
    cx, cy = (w - 1) / 2.0, (h - 1) / 2.0
    rw = int(round(inner))
    rh = max(4, int(round(rw * 2 / 3.0)))
    x0 = int(round(cx - (rw - 1) / 2.0))
    y0 = int(round(cy - (rh - 1) / 2.0))
    crop = arr[y0:y0 + rh, x0:x0 + rw].copy()
    for i in range(rh):
        dy = (y0 + i) - cy
        if abs(dy) >= r:
            continue
        dx = (r * r - dy * dy) ** 0.5
        # 往内收 3px，避免取到「灰环→旗面」的抗锯齿过渡像素
        li = int(round(cx - dx + 3)) - x0
        ri = int(round(cx + dx - 3)) - x0
        li = max(0, min(rw - 1, li))
        ri = max(0, min(rw - 1, ri))
        if li > 0:
            crop[i, :li] = crop[i, li]
        if ri < rw - 1:
            crop[i, ri + 1:] = crop[i, ri]
    out = Image.fromarray(crop, 'RGB').convert('RGBA')
    _flag_rects[key] = out
    return out


_flag_badges = {}


def flag_badge(raw, px):
    """方形画布 `px×px` 里的矩形国旗（3:2 旗面 + 细白边），跟俱乐部徽同一块 50×50 的坑。

    整体宽度 = px，白边宽 ≈ 4.5% px（50 时 2px），高度自动 3:2 + 白边，垂直居中。
    """
    from PIL import Image, ImageDraw

    key = (id(raw), px)
    if key in _flag_badges:
        return _flag_badges[key]
    px = max(8, int(px))
    bt = max(1, int(round(px * 0.045)))    # 白边
    fw = px - 2 * bt
    fh = max(4, int(round(fw * 2 / 3.0)))
    tw, th = fw + 2 * bt, fh + 2 * bt
    plate = Image.new('RGBA', (tw, th), (242, 242, 242, 255))
    plate.alpha_composite(flag_rect(raw).resize((fw, fh), Image.LANCZOS), (bt, bt))
    canvas = Image.new('RGBA', (px, px), (0, 0, 0, 0))
    canvas.alpha_composite(plate, (0, (px - th) // 2))
    _flag_badges[key] = canvas
    return canvas


# 增能槽图标：游戏原生 `CmnIconBooster_1..5`（按等级配色）+ `_Empty`（灰），
# 位置取官方控件表 BoosterSlot_1/2（240×339 画布）。**格子数 = 非零 id 个数**（见 ef27-card-face §3.8）。
_BOOSTER_SLOTS = ((93, 293, 24, 24), (122, 293, 24, 24))
_BOOSTER_ICONS = {}
_booster_grades = None


def booster_grades():
    """`frames/boosters/booster-grades.json`：{ "96": 3, ... } → 原生图标档位（id → CmnIconBooster_N）。

    来源（2026-11-29 定案）：原生 booster 记录 40 B，`category` 在 bit 296（3 位），
    映射表 `studio/pc-resources/native-booster-layout.json` 的 `native_to_icon = [1,2,3,4,0,5]`
    对应 `native_categories = [CMN, LIVEUPDATE, CATEGORY, SPECIAL, EMPTY, EDGE]`；
    每张卡跑出来的名字/效果在 `frames/boosters/booster-catalog.json`（418 条有原生 category）。
    表里没有的 id（如最常见但未定义的 `136`）仍然按 1 级（蓝）画。
    """
    global _booster_grades
    if _booster_grades is None:
        try:
            _booster_grades = json.loads((BOOSTERS / 'booster-grades.json').read_text('utf-8'))
        except Exception:                    # noqa: BLE001
            _booster_grades = {}
    return _booster_grades


def _booster_icon(grade, variant=''):
    """增能图标贴图。`variant=''` 是竖版用的 104px 大图；`tiny`/`small` 是原生的小尺寸套
    （`CmnIconBoosterTiny_*` 36px / `CmnIconBoosterSmall_*` 68px，见 `ef27-card-face` §3.12）。
    """
    from PIL import Image
    key = (grade, variant)
    if key not in _BOOSTER_ICONS:
        # 0 = 原生 EMPTY 类（没有定义/未点亮），用灰色空图标；其余 1..5 按档位配色。
        stem = ('booster_%s_empty.png' % variant) if grade == 0 else ('booster_%s_%d.png' % (variant, grade))
        if variant:
            p = BOOSTERS / stem
            if not p.is_file():
                p = BOOSTERS / ('booster_empty.png' if grade == 0 else 'booster_%d.png' % grade)
        else:
            p = BOOSTERS / ('booster_empty.png' if grade == 0 else 'booster_%d.png' % grade)
        if not p.is_file():
            p = BOOSTERS / 'booster_1.png'
        _BOOSTER_ICONS[key] = Image.open(p).convert('RGBA') if p.is_file() else None
    return _BOOSTER_ICONS[key]


# 横版增能底板：原生纹理 `MiniCard_Void_Base_Plate_Booster`（180×120，底板在 (53,92)-(127,120)）
MINI_PLATE = 'plate_mini_180.png'


def mini_plate(size=(180, 120)):
    """横版增能底板（原生纹理；整张 180×120 对齐画布，直接铺）。"""
    from PIL import Image
    p = BOOSTERS / MINI_PLATE
    if not p.is_file():
        return None
    im = Image.open(p).convert('RGBA')
    if im.size != size:
        im = im.resize(size, Image.LANCZOS)
    return im


# 空增能槽：`136` 是占位值——官方 418 行 booster 表里**没有它**、效果表里它也是空字符串，
# 却是模板池里最常见的值（15,447 张里 1,629 张）。用户 2026-11-29：「第二个字段填 136 就是空」
# → 画灰色 `booster_empty`，不画彩色图标。（另有猜测：3 元素 = 第一槽 / 第二初始槽 / 第二覆盖槽。）
EMPTY_BOOSTER_IDS = {136}


def booster_grade_of(bid):
    """booster id → 图标档位：占位 id → 0（灰空槽）；已知 id 查表；未知 → 1（蓝）。"""
    try:
        bid = int(bid)
    except (TypeError, ValueError):
        return 1
    if bid in EMPTY_BOOSTER_IDS:
        return 0
    raw = booster_grades().get(str(bid))
    try:
        return int(raw) if raw is not None else 1
    except (TypeError, ValueError):
        return 1


def draw_boosters(img, row, size=(240, 340), slots=None, unit=(240, 339), single_dx=16,
                  icon=''):
    """按 `booster_ids` 里的非零项画增能槽图标（最多 2 格，当前版本上限）。

    判定口径（`ef27-card-face` §3.8，**别另写一套**）：`booster_ids` 里的**非零个数 = 格数**，
    图标按 id 查 `booster_grade_of()`（原生 category → `booster_1..5`），`136` = 空槽 → 灰 `booster_empty`。
    是否画整块槽位（大图是卡框梯形突起、横版是 `MiniCard_Void_Base_Plate_Booster`）由调用方决定。

    `slots`/`unit` 给不同画布用：默认是竖版 240×339 的 `BoosterSlot_1/2`；横版 180×120 传
    `LAND_SLOTS`/`UNIT`。`icon='small'` 用原生 68px 小图标（**横版就用这套**）；
    `tiny`（36px）也支持但现在**不用**（2026-11-29 用户：small 就够，tiny 没必要）。
    只有 1 格时右移 `single_dx`（竖版 = 官方 Translation 16，居中）。
    """
    from PIL import Image
    ids = [int(x) for x in (row.get('booster_ids') or []) if x]
    if not ids:
        return img
    w, h = size
    uw, uh = unit
    use = list(slots or _BOOSTER_SLOTS)
    if len(ids) == 1:
        x, y, bw, bh = use[0]
        use = [(x + single_dx, y, bw, bh)]
    for (x, y, bw, _bh), bid in zip(use, ids[:len(use)]):
        ic = _booster_icon(booster_grade_of(bid), icon)
        if ic is None:
            continue
        px = max(6, int(round(bw * w / float(uw))))
        img.alpha_composite(ic.resize((px, px), Image.LANCZOS),
                            (int(x * w / float(uw)), int(y * h / float(uh))))
    return img


def draw_date_badge(text, size=(240, 340)):
    """画日期角标（`11 Jan '15` 这种），返回整张画布大小的透明层。

    标定依据：游戏 `Variation2022/<设计>_f09_<卡>_` 里烘好的日期文字，
    在 240×340 上 bbox = **(79,222)-(161,239)，82×17**（"25 May '05"）。
    用 `eFootballSans-Bold` **17px** + 1px 描边、文字中心 (120, 228) 画出来 bbox 完全一致。
    对应官方 `Text_Date` 控件（x70 y216 h25 / size13 / Bold / center / 1px 描边 30% 黑）——
    控件表里的 size 单位不是像素，所以按烘好的纹理反标定。
    """
    from PIL import Image, ImageDraw, ImageFont

    if not text:
        return None
    from PIL import ImageFont

    w, h = size
    sy = h / 340.0
    px = max(8, int(round(17 * sy)))
    font = None
    for cand in (HERE / 'frames' / 'fonts' / 'eFootballSans-Bold.otf',
                 STUDIO / 'src' / 'tools' / 'card-redraw' / '_data' / 'pc1000' / 'frames' / 'fonts' / 'eFootballSans-Bold.otf',
                 Path('C:/Windows/Fonts/msyhbd.ttc'), Path('C:/Windows/Fonts/arialbd.ttf')):
        try:
            font = ImageFont.truetype(str(cand), px)
            break
        except OSError:
            continue
    if font is None:
        font = ImageFont.load_default()
    layer = Image.new('RGBA', size, (0, 0, 0, 0))
    ImageDraw.Draw(layer).text(
        (int(round(120 * w / 240.0)), int(round(228 * sy))), text, anchor='mm', font=font,
        fill=(255, 255, 255, 255), stroke_width=max(1, int(round(sy))),
        stroke_fill=(0, 0, 0, 76))
    return layer


POTW_GREEN_ROW = '3_0_0'      # 官方表 00FF00 绿
POTW_PURPLE_ROW = '3_0_2'     # 官方表 5A00FF 紫（此前永远选不到）
# POTW 的官方变体（frames/color.json 的 3_0_* 行）：行号、RGB、标称色相。
# 2026-11-29 起不再只判绿/紫，而是按卡面外圈色相找最近的一行（411–414 就是金 42/43°，被二分错判成绿）。
POTW_ROWS = (
    ('3_0_0', (0, 255, 0), 120.0),      # 绿
    ('3_0_6', (200, 255, 0), 72.0),     # 黄绿
    ('3_0_3', (165, 140, 75), 43.0),    # 金棕
    ('3_0_10', (200, 150, 30), 42.0),   # 橙金
    ('3_0_2', (90, 0, 255), 261.0),     # 紫
    ('3_0_7', (0, 68, 129), 208.0),     # 蓝
    ('3_0_9', (255, 0, 15), 356.0),     # 红
    ('3_0_12', (0, 157, 80), 150.0),    # 深绿
)
POTW_MAX_HUE_DEV = 48.0                 # 偏离所有标称色相超过这个角度 → 回退绿
_POTW_CACHE = {}


def _potw_scores(img, frac=0.06):
    """卡面**外圈**（卡框所在位置）里紫 / 绿各占多少像素。

    只看饱和（S>0.30）且不暗（V>0.15）的像素：紫 = 235~305°（官方紫 5A00FF 约 262°），
    绿 = 70~175°。返回 (purple, green)。只用于报表/统计，判定走 `potw_match()`。
    """
    import colorsys

    im = img.convert('RGB')
    w, h = im.size
    m = max(2, int(min(w, h) * frac))
    px = im.load()
    purple = green = 0
    for y in range(h):
        edge = y < m or y >= h - m
        for x in range(w):
            if not edge and m <= x < w - m:
                continue
            r, g, b = px[x, y]
            hh, ss, vv = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
            if ss < 0.30 or vv < 0.15:
                continue
            deg = hh * 360.0
            if 235 <= deg <= 305:
                purple += 1
            elif 70 <= deg <= 175:
                green += 1
    return purple, green


def _potw_hsv(img, frac=0.06):
    """卡面外圈的（圆均值色相°, 均值饱和度, 均值明度, 样本数）；没有饱和像素返回 None。"""
    import colorsys
    import math

    im = img.convert('RGB')
    w, h = im.size
    m = max(2, int(min(w, h) * frac))
    px = im.load()
    sc = ss = ssum = vsum = 0.0
    n = 0
    for y in range(h):
        edge = y < m or y >= h - m
        for x in range(w):
            if not edge and m <= x < w - m:
                continue
            r, g, b = px[x, y]
            hh, sat, vv = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
            if sat < 0.30 or vv < 0.15:
                continue
            ang = hh * 2 * math.pi
            sc += math.cos(ang) * sat
            ss += math.sin(ang) * sat
            ssum += sat
            vsum += vv
            n += 1
    if not n:
        return None
    return (math.degrees(math.atan2(ss, sc)) + 360.0) % 360.0, ssum / n, vsum / n, n


def potw_match(art):
    """POTW 的变体行：按卡面外圈色相在官方 `3_0_*` 变体里找最近的一行。

    返回 (行号, 诊断信息 dict)。取样不足（<150 个饱和像素）或色相离所有变体都 >48° 时回退绿。
    """
    import colorsys

    info = _potw_hsv(art)
    empty = {'hue': None, 'sat': None, 'val': None, 'n': 0, 'dev': None}
    if not info or info[3] < 150:
        return POTW_GREEN_ROW, empty
    hue, sat, val, n = info
    best = None
    for row, rgb, rh in POTW_ROWS:
        rs, rv = colorsys.rgb_to_hsv(rgb[0] / 255.0, rgb[1] / 255.0, rgb[2] / 255.0)[1:]
        d = abs(hue - rh) % 360.0
        d = min(d, 360.0 - d)
        score = d / 180.0 + 0.6 * abs(sat - rs) + 0.4 * abs(val - rv)
        if best is None or score < best[0]:
            best = (score, row, d)
    out = {'hue': round(hue, 1), 'sat': round(sat, 3), 'val': round(val, 3),
           'n': n, 'dev': round(best[2], 1)}
    return (POTW_GREEN_ROW if best[2] > POTW_MAX_HUE_DEV else best[1]), out


_POTW_TABLE = {'key': None, 'rows': {}, 'path': None}

# 期次颜色表：**首选**（2026-11-29 用户要求「直接读表画」，运行时不猜）
# 开发目录读外层 `work\ef27-card-render\potw-agent-colors.json`；发行包里读 `cardrender\` 内那份。
POTW_TABLE_PATHS = (HERE.parent / 'potw-agent-colors.json', HERE / 'potw-agent-colors.json')


def potw_table():
    """读期次颜色表 → {agent(str): 行号}；文件变了（mtime/size）自动重载，找不到返回 {}。"""
    for p in POTW_TABLE_PATHS:
        try:
            st = p.stat()
        except OSError:
            continue
        key = (str(p), round(st.st_mtime, 2), st.st_size)
        if _POTW_TABLE['key'] == key:
            return _POTW_TABLE['rows']
        try:
            data = json.loads(p.read_text('utf-8'))
        except (OSError, ValueError):
            continue
        rows = {}
        for item in data.get('agents') or []:
            agent, row = item.get('agent'), item.get('row')
            if agent is not None and row:
                rows[str(int(agent))] = row
        _POTW_TABLE.update(key=key, rows=rows, path=str(p))
        return rows
    return {}


_POTM_TABLE = {'key': None, 'rows': {}, 'path': None}

# POTM（0301）期次颜色表：官方表有 13 行（3_1_0..3_1_12），但「哪一期用哪行」不在数据里，
# 只能按设计级 f01 取样归档（2026-11-29 自动生成，见 frames\potm-agent-colors.json 的 _method）。
# 命中就用表里的行；没命中的期次仍用官方 3_1_0（青色），别再去猜。
POTM_TABLE_PATHS = (HERE.parent / 'potm-agent-colors.json', HERE / 'potm-agent-colors.json')


def potm_table():
    """读 POTM 期次表 → {agent(str): 行号}；支持 `rows` 字典或 `agents` 列表两种写法。"""
    for p in POTM_TABLE_PATHS:
        try:
            st = p.stat()
        except OSError:
            continue
        key = (str(p), round(st.st_mtime, 2), st.st_size)
        if _POTM_TABLE['key'] == key:
            return _POTM_TABLE['rows']
        try:
            data = json.loads(p.read_text('utf-8'))
        except (OSError, ValueError):
            continue
        rows = {}
        for ag, row in (data.get('rows') or {}).items():
            if row:
                try:
                    rows[str(int(ag))] = str(row)
                except (TypeError, ValueError):
                    continue
        for item in data.get('agents') or []:
            try:
                rows[str(int(item['agent']))] = str(item['row'])
            except (KeyError, TypeError, ValueError):
                continue
        _POTM_TABLE.update(key=key, rows=rows, path=str(p))
        return rows
    return {}


def potm_row(card_id):
    """POTM 这一期该用哪个配色行：表里有就返回（如 `3_1_6`），否则官方默认 `3_1_0`。"""
    try:
        agent = (int(card_id) >> 28) & 0xFFF
    except (TypeError, ValueError):
        return '3_1_0'
    return potm_table().get(str(agent)) or '3_1_0'


def potw_row(art, card_id=None):
    """POTW（`0x30`）用哪个配色行：**先查期次颜色表**，表里没有才退回卡面取色。

    存档/位域里没有颜色字段（2452 张全叫 `Trending`），颜色本质是按期次（agent）定的，
    表 `potw-agent-colors.json` 已经把 223 期都测过：命中就**完全不看画布**，避免被
    「关掉静态底」的深色画布误判成绿（2026-11-29 507/508 那批绿框的根因）。

    表未覆盖（新期次）才走 `potw_match()` 取色，且**取样不可信（n<150）时不写缓存**。
    """
    if card_id:
        try:
            agent = (int(card_id) >> 28) & 0xFFF
        except (TypeError, ValueError):
            agent = None
        if agent is not None:
            row = potw_table().get(str(agent))
            if row:
                return row
    key = str(card_id or '')
    if key in _POTW_CACHE:
        return _POTW_CACHE[key]
    try:
        row, info = potw_match(art)
    except Exception:                          # noqa: BLE001
        return POTW_GREEN_ROW                  # 异常不回退缓存
    if (info.get('n') or 0) >= 150:            # 只有取样可信才记
        _POTW_CACHE[key] = row
    return row


def frame_row(card_id, art=None):
    """卡号 → 卡框配色行名（竖版/横版共用）。

    `<高nibble>_<子类nibble>_0`；POTW(`3_0`) 查期次表/取色、POTM(`3_1`) 查期次表；
    行不存在时依次退 `<高>_0_<低>`、`<高>_0_0`。`art` 只有 POTW 表未命中时才用得到。
    """
    style = (int(card_id) >> 40) & 0xFF
    hi, sub = (style >> 4) & 0xF, style & 0xF
    row = '%d_%d_0' % (hi, sub)
    if hi == 3 and sub == 0:                 # POTW：绿/紫按卡面取色定（官方表只有一个变体位）
        row = potw_row(art, card_id)
    elif hi == 3 and sub == 1:               # POTM：13 个变体行，按期次表取；表没命中用 3_1_0
        row = potm_row(card_id)
    if cardface.palette4_row(row) is None:
        for cand in ('%d_0_%d' % (hi, sub), '%d_0_0' % hi):
            if cardface.palette4_row(cand) is not None:
                row = cand
                break
    return row


def frame_flat(card_id):
    """促销版卡框整体染色（欧冠紫 / 某期柠檬绿）：按 `<子类>_<agent>` 查 `frames/promo-colors.json`。"""
    style = (int(card_id) >> 40) & 0xFF
    agent = (int(card_id) >> 28) & 0xFFF
    try:
        return cardface.promo_color(style, agent)
    except Exception:                     # noqa: BLE001
        return None


def render(art, card_id, size=(240, 340), badge=True, layout=None, date=True, row=None):
    """合成图 → 完整卡面（卡框 + OVR + 位置 + 队徽 + 名字 + 星级）。

    layout='std' 时走普卡版式（中间名字条 + 底部星级 + 右下 e 标志）。
    `date=False`：不画日期角标（对比图里「原版」那一栏用）。
    `row=`：外部直接给展示信息（加卡器预览用——那张卡还没进 gameplayers，
    查存档只会拿到空行）。不给就走 `card_row(card_id)`。
    """
    from PIL import Image

    row = row or card_row(card_id)
    frame_type = FRAME_TYPE.get(row.get('type') or '', row.get('type') or '')
    # 配色行 = <高nibble>_<子类nibble>_<变体>；POTW/POTM 走期次表——统一在 `frame_row()` 里算，
    # 横版（`land_frame_overlay`）用同一个函数，保证竖版/横版同色。
    color_row = frame_row(card_id, art)
    keep = cardface._badge
    # 促销版卡框色（欧冠紫 / 某期柠檬绿等）：按 <子类>_<agent> 查 frames/promo-colors.json
    flat = frame_flat(card_id)
    em = None
    is_flag = False
    if badge and row.get('club') not in (None, '', '0'):
        try:
            em = emblem(row['club'])
        except Exception:                   # noqa: BLE001
            em = None
    # 没有俱乐部徽但有国家队 → 放**矩形国旗**（3:2 + 细白边），坑位跟俱乐部徽完全一样（18,81,50,50）
    if em is None and row.get('nt'):
        try:
            em = flag(row.get('nation'))
        except Exception:                   # noqa: BLE001
            em = None
        is_flag = em is not None
    if em is None:
        cardface._badge = lambda px: None
    elif is_flag:
        cardface._badge = lambda px: flag_badge(em, px)
    else:
        cardface._badge = lambda px: em.resize((px, px), Image.LANCZOS)
    info = {'ovr': row.get('ovr'), 'position': row.get('position'), 'name': row.get('name'),
            'card_id': card_id}      # card_id 只给 cardface 算 agent（Trending 名字抬不抬）
    # 日期角标（可选）：先贴在卡面上、再画卡框/文字，层序跟游戏里 f09 一致（文字压在上面）
    if date and DATE_TEXT:
        db = draw_date_badge(DATE_TEXT, size)
        if db is not None:
            art = art.convert('RGBA').copy()
            art.alpha_composite(db)
    try:
        if layout == 'std':
            img = cardface.decorate_standard(art, frame_type, size, info)
        else:
            img = cardface.decorate_card(art, frame_type, size, info, row=color_row,
                                         boosters=bool(row.get('boosters', True)), flat=flat)
    finally:
        cardface._badge = keep
    if layout == 'std':
        img = draw_stars(img, row.get('stars'), y_ratio=0.930, r_ratio=0.019)
        logo = WIDGETS / 'UiPlayerCardInfo_eFootballLogo.png'
        if logo.is_file():
            lw = max(10, int(0.115 * size[0]))
            im = Image.open(logo).convert('RGBA')
            im = im.resize((lw, int(lw * im.height / im.width)), Image.LANCZOS)
            img.alpha_composite(im, (int(0.995 * size[0]) - lw, int(0.885 * size[1])))
        return img
    img = draw_boosters(img, row, size)
    return draw_stars(img, row.get('stars'))


if __name__ == '__main__':
    import sys as _s
    for cid in _s.argv[1:]:
        print(cid, card_row(cid))
