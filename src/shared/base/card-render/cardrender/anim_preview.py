# -*- coding: utf-8 -*-
"""卡面重绘 · 动态背景预览

把 PlayerCard 的动效层（USM / MPEG-1/2）解成帧，叠到「新版」卡面预览上。

链路：卡号 → layers.anim_layers() 拿层名（如 0501_f10_v）
      → cue4parse 导出该层 .usm（首次 2~4 秒）
      → usm.decode() 解成 PNG 帧（15 fps、240×340）
      → 缓存在 anim-cache/<层>/f_*.png，之后秒开

动效帧是**黑底光效**（黑=不发光），所以默认用「加色」合成，另有滤色 / 正片叠底 / 直接覆盖。
层按设计码/变体共享：一张卡可能挂 2~3 层（`0501` 是 b08 + f10 + m06），
其中 f10/b08 是 240×344 的大卡光效、m06 是 184×120 的横版框，预览默认取 f10。

CLI：
  python anim_preview.py 89129429769559 [--layer 0501_f10_v] [--mode 加色] [--out 目录]
"""
import argparse
import json
import os
import shutil
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
from cardrender_paths import studio_root
STUDIO = studio_root(HERE)
ROOT = Path(os.environ.get('EF27_GAME_ROOT') or HERE.parents[3])   # 发行包里 addcard 用 EF27_GAME_ROOT 指到游戏根（cue4parse -i 要用）
sys.path.insert(0, str(HERE))

import layers  # noqa: E402
import usm  # noqa: E402
import cue_env  # noqa: E402

CACHE = Path(os.environ.get('EF27_CARD_ANIM')
             or (STUDIO / 'src' / 'tools' / 'card-redraw' / '_data' / 'cache' / 'anim'))
FPS = 15
SIZE = (240, 340)


def _frame_files(folder):
    webp = sorted(folder.glob('f_*.webp'))
    return webp or sorted(folder.glob('f_*.png'))


def _frames_to_webp(files):
    """预览帧转 WebP（保留透明通道）；转换失败则保留原 PNG。"""
    try:
        from PIL import Image
    except Exception:
        return list(files)
    out = []
    for p in files:
        if p.suffix.lower() == '.webp':
            out.append(p)
            continue
        wp = p.with_suffix('.webp')
        try:
            Image.open(p).convert('RGBA').save(wp, 'WEBP', quality=80, method=4)
            p.unlink()
            out.append(wp)
        except Exception:
            out.append(p)
    return sorted(out)


def prune_cache(keep=None):
    """按总大小上限淘汰最旧的动效缓存目录；默认 768 MB（EF27_CARD_ANIM_CACHE_MB）。"""
    try:
        limit = int(os.environ.get('EF27_CARD_ANIM_CACHE_MB') or 768) * 1024 * 1024
    except ValueError:
        limit = 768 * 1024 * 1024
    try:
        entries = []
        for p in CACHE.iterdir():
            if not p.is_dir() or p.name == 'src' or p.name == keep:
                continue
            size = 0
            newest = 0.0
            for f in p.rglob('*'):
                if not f.is_file():
                    continue
                try:
                    st = f.stat()
                except OSError:
                    continue
                size += st.st_size
                newest = max(newest, st.st_mtime)
            entries.append((newest, size, p))
        total = sum(e[1] for e in entries)
        for _, size, p in sorted(entries):
            if total <= limit:
                break
            shutil.rmtree(p, ignore_errors=True)
            shutil.rmtree(CACHE / 'src' / p.name, ignore_errors=True)
            total -= size
    except OSError:
        pass
MODES = ('背景（人物遮罩）', '加色', '滤色', '正片叠底', '直接覆盖')
# f10 在预设表里 blend = screen，叠整卡时用滤色
OVERLAY_BLEND = '滤色'
# 大卡光效优先：f10 是整卡流光，b08 是描边光；m06/b02 是横版框（尺寸不同）
# 2026-11-29 用户定（动效语义，别再改回去）：
#   f02 = **主体动效**（预览默认看这个）、f05 = **辅助动效**、f10 = **卡面流光**（只当 overlay）。
# 所以：① 背景默认先 f02、再 f05；② f10 / b08 不再当背景层（它们只走 overlay）；
# ③ 没有背景层时兜底选层也按 主体 → 辅助 → 流光。
BG_PREFER = ('f02', 'f05')
PREFER = ('f02', 'f05', 'f10', 'b08', 'f04')

_mem = {}
_PRESETS = None
_NAME_MAP = None


def name_map():
    r"""每张卡的层名 → 实际共用资源名。

    运行时由 `cardrender.runtime_map` 从 dt200 + Download 下 dt*.cpk 的
    `common/etc/playercard/filenameConvTable.csv` 提取并缓存；读取失败才用内置
    `anim-map.csv`（由 `update_anim_map.py` 生成）。例：`0601_448_f02 → 0601_355_f02`。
    """
    import runtime_map
    return runtime_map.get_table().get('rows') or {}


def mapped(card_id, slot):
    """这张卡的某个槽实际用哪套资源（不含 `_v`），没有映射返回 None。

    **只查 `<设计>_<期次>_<槽>`**（保持 2026-11-28 的行为不变）：加设计级回退会改掉
    已有卡默认的流光层（POTM/BigTime 等 18 张），原卡预览就不稳了。
    设计级的换算单独走 `movie_name()`，只用于把「索引里的别名层」翻译成能播的影片名。
    """
    style, agent = card_agent(card_id)
    return name_map().get('%s_%s_%s' % (style, agent, slot))


def movie_name(layer, names=None):
    """层名（索引里的 ManaTexture 名 / 别名）→ 容器里**真能播**的影片名，读不出来返回 None。

    `0601_b08_v → 0300_b08_v`、`0601_448_f02_v → 0601_355_f02_v`；
    本身已经是影片名（`0601_m06_v`）的原样返回。
    """
    names = set(all_layers()) if names is None else names
    if layer in names:
        return layer
    base = layer[:-2] if layer.endswith('_v') else layer
    hit = name_map().get(base)
    if hit and (hit + '_v') in names:
        return hit + '_v'
    return None


def presets():
    """原生卡预设表：(native_style, native_agent) → 该设计的层配置（含影片名）。"""
    global _PRESETS
    if _PRESETS is None:
        path = Path(os.environ.get('EF27_CARD_PRESETS') or
                    (HERE / 'native-card-presets.json' if (HERE / 'native-card-presets.json').is_file()
                     else ROOT / 'studio' / 'resources' / 'native-card-presets.json'))
        rows = json.loads(path.read_text('utf-8'))['rows'] if path.is_file() else []
        _PRESETS = {(r.get('native_style'), r.get('native_agent')): r for r in rows}
    return _PRESETS


def card_agent(card_id):
    """卡号位段 → (设计码, agent)。bits 40-47 = native_style，bits 28-39 = native_agent。"""
    i = int(card_id)
    b = (i >> 40) & 0xFF
    return '0%x0%x' % (b >> 4, b & 0xF), (i >> 28) & 0xFFF


def card_videos(card_id):
    """预设表里这张卡配置的视频层 [(slot, 影片名)]，按「背景优先」排序（f05/f02 → f10）。"""
    style, agent = card_agent(card_id)
    row = presets().get((style, agent))
    if not row:
        return []
    order = {'f05': 0, 'f02': 1, 'f10': 2}
    out = [(l.get('slot'), l.get('name')) for l in row.get('layers') or []
           if l.get('kind') == 'video' and l.get('name')]
    out.sort(key=lambda t: order.get(t[0], 9))
    return out


def _design_of(card_id):
    """卡号高位字节 → 索引里的设计码（0x50 → '0500'，不是 '0050'）。"""
    b = (int(card_id) >> 40) & 0xFF
    return '0%x0%x' % (b >> 4, b & 0xF)


def overrides():
    """人工映射表：`anim-overrides.json`。

    键可以是卡号，也可以是 "0601/448"；值可以是影片名字符串（= 背景层），
    也可以是 {"bg": "...", "f10": "..."} 这样的分槽写法。
    """
    path = HERE / 'anim-overrides.json'
    if not path.is_file():
        return {}
    try:
        return json.loads(path.read_text('utf-8'))
    except (OSError, ValueError):
        return {}


def _ov_layers(card_id):
    """把 overrides 里这张卡的条目摊平成 {槽: 影片名}（字符串值归到 bg）。"""
    ov = overrides()
    style, agent = card_agent(card_id)
    out = {}
    for key in ('%s/%s' % (style, agent), str(card_id)):
        v = ov.get(key)
        if isinstance(v, str):
            out.setdefault('bg', v)
        elif isinstance(v, dict):
            out.update(v)
    return out


def background_layer(card_id):
    """这张卡该用哪条背景片。

    优先级：人工映射 → `anim-map.csv`（游戏自己的层名换算表，最准）分槽 f05/f02
    → 预设表 (style, agent) 的 f05/f02 → `<设计>_<agent>_X_v` → `<设计>_0_X_v` → `<设计>_X_v`。
    """
    names = set(all_layers())
    ov = _ov_layers(card_id)
    name = ov.get('bg') or ov.get('f05') or ov.get('f02')
    if name and name in names:
        return name
    for slot in ('f05', 'f02'):
        target = mapped(card_id, slot)
        if target and target + '_v' in names:
            return target + '_v'
    for slot, name in card_videos(card_id):
        if slot in ('f05', 'f02') and name in names:
            return name
    style, agent = card_agent(card_id)
    for suf in BG_PREFER:
        for cand in ('%s_%s_%s_v' % (style, agent, suf),
                     '%s_0_%s_v' % (style, suf),
                     '%s_%s_v' % (style, suf)):
            if cand in names:
                return cand
    return None


def overlay_layer(card_id):
    """叠加流光层（f10）：这类光效盖在整张卡上（人物也加），和背景层分开。"""
    names = set(all_layers())
    ov = _ov_layers(card_id)
    name = ov.get('f10') or ov.get('overlay')
    if name and name in names:
        return name
    target = mapped(card_id, 'f10')
    if target and target + '_v' in names:
        return target + '_v'
    for slot, n in card_videos(card_id):
        if slot == 'f10' and n in names:
            return n
    style, _agent = card_agent(card_id)
    cands = ['%s_f10_v' % style]
    # `0300_f10_v` 只是「借 POTW 的流光」，只有这个设计本身有动效数据时才借；
    # 像 POTS（0302）容器里一条影片都没有，硬塞一支 0300 的流光等于凭空叠了一层（2026-11-29 审计）。
    if style in (layers.load().get('anim') or {}):
        cands.append('0300_f10_v')
    for cand in cands:
        if cand in names:
            return cand
    return None


def _cue_exe():
    return cue_env.cue_exe()


def list_movies():
    """容器里全部 USM 影片名（cue4parse 列目录）。"""
    import subprocess
    key = os.environ.get('EF27_CARD_KEY') or usm._aes_key()
    if not key:
        return []
    exe = _cue_exe()
    if not exe.is_file():
        return []
    r = subprocess.run([str(exe), '-i', str(ROOT / 'game'), '-k', key, *cue_env.args(),
                        '-p', '*PlayerCard/*.usm', '-l'],
                       capture_output=True, text=True, encoding='utf-8', errors='ignore',
                       timeout=180,
                       creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    names = []
    for line in (r.stdout or '').splitlines():
        line = line.strip()
        if line.startswith('PesConsole/Content/Movies/PlayerCard/'):
            names.append(line.rsplit('/', 1)[-1])
    return sorted(set(names))


def all_layers():
    """容器里全部 320 个动效层名（cue4parse -l，结果缓存一天）。"""
    cache = CACHE / 'usm-names.json'
    if cache.is_file() and time.time() - cache.stat().st_mtime < 86400:
        try:
            cached = json.loads(cache.read_text('utf-8'))
            if cached:
                return cached
        except (OSError, ValueError):
            pass
    names = [n[:-4] for n in list_movies()]
    # key 还没准备好时 list_movies() 会返回空；不要把空列表缓存一天，否则之后有 key 也看起来像「没有动态层」。
    if names:
        CACHE.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(names, ensure_ascii=False), 'utf-8')
    return names


def layers_for(card_id):
    """该卡会用到的动效层名（设计级 + 本卡变体级），**只返回真能播的影片名**。

    索引 `native-layers.json["anim"]` 列的是 ManaTexture 层名（`0601_b08_v` / `0601_f10_v`），
    它们的片子挂在设计级换算上（→ `0300_b08_v` / `0300_f10_v`）。以前把索引名直接塞下拉，
    选中就「导出不到 usm」，还会把预览线程打死（2026-11-29 修，见 `ef27-card-face` §8.16）。
    索引给空时回退到「容器里 320 支影片」里按设计码前缀捞，但只留**设计级**与**本期次**，
    不再把同设计其它期次的片子全列出来。
    """
    names = set(all_layers())
    design, agent = card_agent(card_id)
    out = []

    def add(name):
        if not name or name not in names or name in out:
            return
        if '_m06' in name or '_m02' in name:   # 184×120 / 180×120 的横版层（含 `_lim` 变体），当 240×340 背景播会拉伸
            return
        out.append(name)

    # 1) 这张卡实际会播的两支（背景 / 流光）
    add(background_layer(card_id))
    add(overlay_layer(card_id))
    # 2) 表里映射到本期次/设计级的槽
    for slot in ('f02', 'f05', 'f10'):
        hit = mapped(card_id, slot)
        if hit:
            add(hit + '_v')
    # 3) 索引层名（翻译成真影片名）
    try:
        raw = layers.anim_layers(card_id)
    except Exception:              # noqa: BLE001  卡不在索引里
        raw = []
    for n in raw:
        add(movie_name(n, names))
    # 4) 兜底：设计级 + 本期次（只留设计级与本期次，别列他期）
    for n in all_layers():
        if not n.startswith(design + '_'):
            continue
        parts = n.split('_')
        if len(parts) < 2 or not parts[1].isdigit() or parts[1] in ('0', str(agent)):
            add(n)
    # 5) 这个槽映射到**别的期次**时，`<设计>_0_<槽>_v` 属于「别的期次」，去掉；
    #    映射目标本身就是设计默认（如 `0100_2_f05 → 0100_0_f05`）时反而要留下。
    superseded = set()
    for slot in ('f02', 'f05', 'f10'):
        hit = mapped(card_id, slot)
        if hit and hit != '%s_0_%s' % (design, slot):
            superseded.add('%s_0_%s_v' % (design, slot))
    return [n for n in out if n not in superseded]


def pick(names):
    """默认选哪层：优先整卡流光，其次第一个。"""
    for key in PREFER:
        for n in names:
            if n.endswith('_' + key + '_v'):
                return n
    return names[0] if names else None


def ensure(layer):
    """确保该层已解成帧；返回 (帧文件列表, 是否命中缓存)。"""
    folder = CACHE / layer
    meta_path = folder / 'meta.json'
    if meta_path.is_file():
        try:
            meta = json.loads(meta_path.read_text('utf-8'))
            files = _frame_files(folder)
            if len(files) == meta.get('frames') and files:
                return files, True
        except (OSError, ValueError):
            pass
    for old in list(folder.glob('f_*.png')) + list(folder.glob('f_*.webp')):
        try:
            old.unlink()
        except OSError:
            pass
    src = usm.fetch_layer(layer, CACHE / 'src' / layer)
    files, info = usm.decode(src, folder, fps=FPS, size=SIZE)
    files = _frames_to_webp(files)
    meta = {'layer': layer, 'fps': FPS, 'size': list(SIZE), 'frames': len(files),
            'src': src.name, 'src_bytes': src.stat().st_size,
            'built': time.strftime('%Y-%m-%d %H:%M:%S')}
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), 'utf-8')
    shutil.rmtree(CACHE / 'src' / layer, ignore_errors=True)
    prune_cache(keep=layer)
    return files, False


def frames(layer):
    """该层的帧（PIL 图像，内存缓存）；返回 (帧列表, 是否命中缓存)。"""
    if layer in _mem:
        return _mem[layer], True
    from PIL import Image

    files, cached = ensure(layer)
    out = [Image.open(p).convert('RGBA') for p in files]
    _mem[layer] = out
    return out, cached


def frames_from_file(path):
    """把**任意 USM 文件**解成帧（卡面重绘 GUI 里「预览选中的替换影片」用）。

    与 `frames()` 同一条解码链（`usm.decode` → 15 fps / 240×340 帧序列），缓存按
    文件路径 + 大小 + mtime 分组：换了片子就换缓存目录，不会串帧。
    返回 (帧列表, 是否命中缓存)。
    """
    from PIL import Image

    p = Path(path)
    if not p.is_file():
        raise FileNotFoundError(str(p))
    st = p.stat()
    tag = 'file_%s_%dx%d' % (p.stem, st.st_size, st.st_mtime_ns)
    if tag in _mem:
        return _mem[tag], True
    folder = CACHE / tag
    meta_path = folder / 'meta.json'
    files, cached = [], False
    if meta_path.is_file():
        try:
            meta = json.loads(meta_path.read_text('utf-8'))
            files = _frame_files(folder)
            if files and len(files) == meta.get('frames'):
                cached = True
            else:
                files = []
        except (OSError, ValueError):
            files = []
    if not cached:
        files, info = usm.decode(p, folder, fps=FPS, size=SIZE)
        files = _frames_to_webp(files)
        meta = {'source': str(p), 'fps': FPS, 'size': list(SIZE), 'frames': len(files),
                'src_bytes': st.st_size, 'src_mtime': st.st_mtime_ns,
                'built': time.strftime('%Y-%m-%d %H:%M:%S')}
        try:
            meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), 'utf-8')
        except OSError:
            pass
        prune_cache(keep=tag)
    out = [Image.open(f).convert('RGBA') for f in files]
    _mem[tag] = out
    return out, cached


def composite(base, frame, mode='加色'):
    """把一帧动效叠到卡面预览上；动效黑底=不发光，加色后黑处保持不变。"""
    from PIL import Image, ImageChops

    b = base.convert('RGBA')
    if frame.size != b.size:
        frame = frame.resize(b.size, Image.LANCZOS)
    f = frame.convert('RGB')
    if mode == '直接覆盖':
        return f.convert('RGBA')
    if mode == '正片叠底':
        out = ImageChops.multiply(b.convert('RGB'), f)
    elif mode == '滤色':
        out = ImageChops.screen(b.convert('RGB'), f)
    else:
        out = ImageChops.add(b.convert('RGB'), f)
    out = out.convert('RGBA')
    out.putalpha(b.getchannel('A'))
    return out


def composite_behind(base, frame, person_alpha=None):
    """「背景在人物后面」：动效只加在人物轮廓之外，人物本体不被染色。

    person_alpha = 人物层 `_l` 的透明通道（255=人物）。拿不到就退化成整卡加色。
    """
    from PIL import Image, ImageChops

    b = base.convert('RGBA')
    if frame.size != b.size:
        frame = frame.resize(b.size, Image.LANCZOS)
    if person_alpha is None:
        return composite(base, frame, '加色')
    inv = ImageChops.invert(person_alpha.convert('L').resize(b.size, Image.LANCZOS))
    out = Image.composite(ImageChops.add(b.convert('RGB'), frame.convert('RGB')),
                          b.convert('RGB'), inv)
    out = out.convert('RGBA')
    out.putalpha(b.getchannel('A'))
    return out


def main():
    ap = argparse.ArgumentParser(description='动态背景预览（USM → 帧 → 叠到卡面）')
    ap.add_argument('card_id')
    ap.add_argument('--layer')
    ap.add_argument('--mode', default='加色', choices=MODES)
    ap.add_argument('--out', default='.tmp/anim-check')
    ap.add_argument('--every', type=int, default=10, help='每隔多少帧存一张对照图')
    args = ap.parse_args()

    names = layers_for(args.card_id)
    layer = args.layer or background_layer(args.card_id) or pick(names)
    print('卡片 %s 的动效层：%s' % (args.card_id, names or '无'))
    if not layer:
        raise SystemExit('这张卡没有动效层')
    print('用层 %s' % layer)
    fs, cached = frames(layer)
    print('%d 帧，%s（%s）' % (len(fs), fs[0].size, '缓存' if cached else '新导出'))

    import preview  # 只在 CLI 里用，避免 GUI 启动变慢

    _before, after, _pair = preview.compare(args.card_id, {})
    alpha = None
    try:
        p = preview.fetch_orig(args.card_id).get('_l')
        if p:
            from PIL import Image
            alpha = Image.open(p).convert('RGBA').getchannel('A')
    except Exception:                       # noqa: BLE001
        alpha = None
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for i in range(0, len(fs), max(1, args.every)):
        if args.mode.startswith('背景'):
            img = composite_behind(after, fs[i], alpha)
        else:
            img = composite(after, fs[i], args.mode)
        img.save(out / ('anim_%04d.png' % i))
    print('对照图 → %s' % out)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
