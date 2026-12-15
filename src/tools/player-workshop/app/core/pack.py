"""卡面重绘 · 出包（阶段 1）

给定卡号 + 换图，组 items 并打成 `~mods` 容器（`.pak/.utoc/.ucas`）。
槽位由 `cardrender.layers` 按 native-layers.json 决定：**不存在的槽位直接拒绝，不静默丢弃**
（这是与旧 CLI 的差别——那边传了用不上的层只会被认为"没换"）。

用法：
  python build.py 89138019757152 --check                    # 只看这张卡能换哪几层
  python build.py 89138019757152 --bg 底纹.png --portrait 人物.png --small 小图.png \
        [--extra 角标.png|transparent] [--anim off] [--name CF_xxx_P] [--out 目录] \
        [--preview] [--dry]

槽位 -> 资源路径（全部在 PesConsole/Content/Assets/ui/Data/Thumbnail/Player/ 下）：
  f01  Variation2022/<设计>_f01_<卡号>_   240×340  design_f01  cover   底纹（0300/0301 是整卡面）
  f09  Variation2022/<设计>_f09_<卡号>_   240×340  design_f01  cover   角标
  _l   Variation2022/<卡号>_l            240×340  card_l      contain 人物大图（透明底）
  _    Variation2022/<卡号>_             180×180  portrait_small cover 列表小图
  anim Variation2022/<设计>_f10_v ...    4×4      design_f01  —       动态层透明化（共享！）
"""
import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent      # app/core
PROJ = HERE.parent.parent                   # player-workshop
sys.path.insert(0, str(HERE))
_APP = HERE.parent
if str(_APP) not in sys.path:
    sys.path.insert(0, str(_APP))
import roots  # noqa: E402
ROOT = Path(roots.GAME_ROOT)                # 游戏根
STUDIO = Path(roots.STUDIO)
sys.path.insert(0, str(STUDIO / 'src' / 'shared' / 'base' / 'mod-pack'))
CARD_RENDER = STUDIO / 'src' / 'shared' / 'base' / 'card-render'   # 渲染库真实现（cardrender 包）
# 发行包里 cardrender 就摊在本目录（`HERE\cardrender`），这时不再指开发目录，免得加载到旧副本
if not (HERE / 'cardrender').is_dir() and CARD_RENDER.is_dir() and str(CARD_RENDER) not in sys.path:
    sys.path.insert(0, str(CARD_RENDER))

from cardrender import layers  # noqa: E402
from cardrender import face  # noqa: E402
from modpack import image_item, write_mod  # noqa: E402

# 每个槽位的装配方式：fit 与模板由数据决定，不靠调用方传
FIT = {'f01': 'cover', 'f09': 'cover', '_l': 'contain', '_': 'cover'}


def empty_image():
    from PIL import Image
    return Image.new('RGBA', (4, 4), (0, 0, 0, 0))


def collect(card_id, args):
    """校验并收集 (槽位, 图) —— 给了不能换的槽位就报错退出。"""
    by_name = {s['name']: s for s in layers.slots(card_id)}
    editable = [n for n, s in by_name.items() if s['editable']]
    wanted = [('f01', args.bg, '--bg'), ('f09', args.extra, '--extra'),
              ('_l', args.portrait, '--portrait'), ('_', args.small, '--small')]
    picked = []
    for name, value, flag in wanted:
        if not value or value == 'keep':
            continue
        slot = by_name[name]
        if not slot['editable']:
            raise SystemExit('这张卡不能替换 %s（%s）：%s\n  可换的槽位：%s'
                             % (name, flag, slot['reason'], ', '.join(editable) or '无'))
        picked.append((name, slot, value))
    return picked, by_name


def parse_fill(text):
    """--small-bg 的值：#RRGGBB / 颜色名 / 图片路径 / f01 / m01 / b02（设计底纹当底）。"""
    if not text:
        return None
    text = text.strip()
    if text.lower() in ('f01', 'card', '底纹'):
        return 'f01'
    if text.lower() in ('m01', 'design', '设计底纹'):
        return 'm01'
    if text.lower() in ('b02', 'native', '原生'):
        return 'b02'
    if text.startswith('#'):
        h = text[1:]
        if len(h) == 6:
            return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    if text.lower() in ('black', 'white', 'gray', 'grey'):
        return {'black': (0, 0, 0), 'white': (255, 255, 255),
                'gray': (128, 128, 128), 'grey': (128, 128, 128)}[text.lower()]
    if Path(text).is_file():
        return text
    raise SystemExit('看不懂 --small-bg 的值：%s（要 #RRGGBB / 图片路径 / f01 / m01 / b02）' % text)


def resolve_small_fill(card_id, images, raw):
    """把 --small-bg 解析成真正能用的底：f01/m01 抓设计层，b02 走原生小图背景。"""
    fill = parse_fill(raw)
    if fill == 'b02':
        from cardrender import preview
        src = preview.small_bg_b02(card_id)
        if src is None:
            raise SystemExit('这张卡没有 b02 小图背景，--small-bg b02 用不了')
        return src
    if fill == 'm01':
        from cardrender import preview
        src = preview.design_layer(card_id, 'm01') or preview.design_layer(card_id, 'f01')
        if src is None:
            raise SystemExit('这张卡没有 m01/f01 底纹，--small-bg m01 用不了')
        return src
    if fill != 'f01':
        return fill
    src = images.get('f01')
    if src is None:
        from cardrender import preview
        src = preview.design_layer(card_id, 'f01')
    if src is None:
        raise SystemExit('这张卡没有 f01 底纹，--small-bg f01 用不了')
    return src


def slot_defs(card_id, design=None):
    """不查索引，按 layers.SLOTS 组一份槽位定义（新卡号在索引里不存在时用这个）。"""
    design = design or layers.design_of(card_id)
    out = []
    for spec in layers.SLOTS:
        s2 = dict(spec)
        s2["path"] = layers.CONTENT + spec["path"] % {"design": design, "card": str(card_id)}
        s2["present"] = True
        s2["editable"] = True
        s2["reason"] = ""
        out.append(s2)
    return out


def items_for(card_id, images, anim_off=False, mirror=True, small_fill=None, layout=None,
              design=None, extras=None):
    """images: {槽位: 图片路径 / PIL.Image / 'transparent'} -> items。

    槽位不存在于这张卡就直接报错（不静默丢弃）。
    mirror=True 时，人物层同时写到 `Thumbnail/Player/<卡号>_` / `_l`（作者工具的做法，
    游戏某些界面读的是不带 `Variation2022/` 的那份）。
    small_fill 把 `_` 的透明区域压到底色/底图上；layout={槽位: {zoom,dx,dy}} 是拖拽微调。
    """
    by_name = ({s['name']: s for s in slot_defs(card_id, design)}
               if design else {s['name']: s for s in layers.slots(card_id)})
    editable = [n for n, s in by_name.items() if s['editable']]
    items = {}
    for name, value in images.items():
        slot = by_name[name]
        if not slot['editable']:
            raise SystemExit('这张卡不能替换 %s：%s\n  可换的槽位：%s'
                             % (name, slot['reason'], ', '.join(editable) or '无'))
        if value == 'transparent':
            image = empty_image()
        else:
            if isinstance(value, (str, Path)) and not Path(value).is_file():
                raise SystemExit('找不到图片：%s（槽位 %s）' % (value, name))
            image = face.prepare(name, value, small_fill, (layout or {}).get(name))
        items[slot['path']] = image_item(image, slot['template'])
        if mirror and name in ('_', '_l'):
            items[layers.CONTENT + '%s%s' % (card_id, name)] = image_item(image, slot['template'])
    for res, value in (extras or {}).items():
        if value is None:
            continue
        if isinstance(value, dict):
            # 任意设计/agent 级资源：显式给尺寸（f04 240×340、m06 180×120、m02 由调用方定）
            item = image_item(
                value.get('image'), 'design_f01',
                size=tuple(value['size']) if value.get('size') else None,
                fit=value.get('fit') or 'cover')
            items[layers.CONTENT + 'Variation2022/' + res] = item
            # 部分界面/旧版本按根路径找；两份都写，代价只是容器里多一条资源
            items[layers.CONTENT + res] = item
        else:
            items[layers.CONTENT + 'Variation2022/' + res] = image_item(
                face.prepare('f01', value, None, None), 'design_f01')
    if anim_off:
        names = layers.anim_layers(card_id)
        if not names:
            print('  ! 这张卡没有动态层，--anim off 无效果')
        empty = empty_image()
        for res in names:
            items[layers.CONTENT + 'Variation2022/' + res] = image_item(empty, 'design_f01')
    return items


def short_name(card_id):
    """容器名必须短：实测 ≥19 字符的 `CF_<14位卡号>_P` 不被游戏挂载，
    8/14/15 字符的都正常。这里取卡号后 6 位 → `CF297559_P`（10 字符）。"""
    digits = ''.join(ch for ch in str(card_id) if ch.isdigit())[-6:]
    return 'CF%s_P' % digits


MODS = ROOT / 'game' / 'PesConsole' / 'Content' / 'Paks' / '~mods'
MODS_SUBDIR = 'CardFace'          # 2026-11-27 实测：游戏会递归扫描 ~mods 的子目录


def mod_dir():
    return MODS / MODS_SUBDIR


def legacy_names(card_id):
    """历史命名：`CF_<卡号>_P`（19 字符，实测不被挂载，但可能残留在盘上）。"""
    return ['CF_%s_P' % card_id]


def installed_files(card_id, name=None):
    """这张卡在 ~mods\\CardFace 里已装的文件（含旧命名残留）。"""
    names = [name or short_name(card_id)] + legacy_names(card_id)
    out = []
    for base in names:
        for ext in ('.pak', '.utoc', '.ucas'):
            path = mod_dir() / (base + ext)
            if path.is_file():
                out.append(path)
    return out


def revert(card_id, name=None):
    """还原：删掉这张卡已装的容器，游戏启动后就是原版卡面。返回 (删掉, 失败)。"""
    removed, failed = [], []
    for path in installed_files(card_id, name):
        try:
            path.unlink()
            removed.append(path.name)
        except OSError as exc:
            failed.append((path.name, str(exc)))
    return removed, failed


def installed_all():
    """`~mods\\CardFace` 下所有容器文件（本工具专用目录，递归）。"""
    folder = mod_dir()
    if not folder.is_dir():
        return []
    out = [p for p in folder.rglob('*')
           if p.is_file() and p.suffix.lower() in ('.pak', '.utoc', '.ucas')]
    return sorted(out)


def revert_all():
    """一键还原：删掉 `~mods\\CardFace` 下所有容器，所有卡面回原版。"""
    removed, failed = [], []
    for path in installed_all():
        try:
            path.unlink()
            removed.append(path.name)
        except OSError as exc:
            failed.append((path.name, str(exc)))
    return removed, failed


def make_container(card_id, images, out, name=None, anim_off=False, mirror=True,
                   small_fill=None, layout=None, design=None, extras=None):
    """组 items 并写出 ~mods 容器；返回 (三个文件, items)。

    同名旧包会先删掉（这是生成物，反复调参要能覆盖），`write_mod` 本身不覆盖。
    """
    items = items_for(card_id, images, anim_off, mirror=mirror, small_fill=small_fill,
                      layout=layout, design=design, extras=extras)
    if not items:
        raise SystemExit('没有要替换的层：至少给一个槽位')
    name = name or short_name(card_id)
    folder = Path(out)                 # 出包暂存目录（不是游戏读取的 ~mods）
    folder.mkdir(parents=True, exist_ok=True)
    for ext in ('.pak', '.utoc', '.ucas'):
        old = folder / (name + ext)
        if old.is_file():
            old.unlink()
    files = write_mod(folder, name, items)
    return files, items


def layout_of(args):
    return {
        '_l': {'zoom': args.portrait_zoom, 'dx': args.portrait_x, 'dy': args.portrait_y},
        '_': {'zoom': args.small_zoom, 'dx': args.small_x, 'dy': args.small_y,
              'fill_zoom': args.small_bg_zoom, 'fill_dx': args.small_bg_x, 'fill_dy': args.small_bg_y},
    }


def build_items(card_id, picked, args):
    images = {name: value for name, _slot, value in picked}
    return items_for(card_id, images, args.anim == 'off', mirror=not args.no_mirror,
                     small_fill=resolve_small_fill(card_id, images,
                                                   getattr(args, 'small_bg', None)),
                     layout=layout_of(args))


def preview(card_id, args, folder):
    """用现有设计逻辑（compose_card）出成品预览：底纹 -> 人物 -> 角标 -> 文字。"""
    from cardrender import compose_card
    folder.mkdir(parents=True, exist_ok=True)
    big, _ = compose_card.compose(card_id, (240, 340), args.bg,
                                  args.portrait, args.extra if args.extra not in (None, 'keep', 'transparent') else None)
    out = folder / 'preview.png'
    big.save(out)
    print('  预览(240×340):', out)
    if args.small:
        from PIL import Image
        small = Image.open(args.small).convert('RGBA').resize((180, 180), Image.LANCZOS)
        out2 = folder / 'preview_small.png'
        small.save(out2)
        print('  预览(180×180):', out2)


def main():
    ap = argparse.ArgumentParser(description='卡面重绘：按层可用性出 ~mods 包')
    ap.add_argument('card_id')
    ap.add_argument('--bg', help='f01 底纹（240×340）')
    ap.add_argument('--extra', help='f09 角标：图片 / transparent / keep')
    ap.add_argument('--portrait', help='_l 人物大图（240×340，建议透明底）')
    ap.add_argument('--small', help='_ 列表小图（180×180）')
    ap.add_argument('--anim', default='keep', choices=['keep', 'off'])
    ap.add_argument('--name', help='容器名，默认 CF<卡号后6位>_P（**不要超过 18 字符**，否则游戏不挂载）')
    ap.add_argument('--out')
    ap.add_argument('--small-bg', help='小图 _ 的透明区域压到底色（#RRGGBB）/ 底图 / f01 / m01 / b02（b02 = 原生小图背景）；默认保留透明')
    ap.add_argument('--small-zoom', type=float, default=1.0, help='小图人物缩放')
    ap.add_argument('--small-x', type=int, default=0, help='小图人物水平偏移')
    ap.add_argument('--small-y', type=int, default=0, help='小图人物垂直偏移')
    ap.add_argument('--small-bg-zoom', type=float, default=1.0, help='小图背景缩放')
    ap.add_argument('--small-bg-x', type=int, default=0, help='小图背景水平偏移')
    ap.add_argument('--small-bg-y', type=int, default=0, help='小图背景垂直偏移')
    ap.add_argument('--portrait-zoom', type=float, default=1.0, help='_l 人物缩放')
    ap.add_argument('--portrait-x', type=int, default=0, help='_l 人物水平偏移')
    ap.add_argument('--portrait-y', type=int, default=0, help='_l 人物垂直偏移')
    ap.add_argument('--no-mirror', action='store_true',
                    help='人物层不镜像写到 Thumbnail/Player/ 根目录')
    ap.add_argument('--check', action='store_true', help='只打印层清单')
    ap.add_argument('--preview', action='store_true', help='出预览图（不打包）')
    ap.add_argument('--dry', action='store_true', help='只列 items，不写容器')
    ap.add_argument('--revert', action='store_true', help='还原：删掉这张卡已装的容器')
    args = ap.parse_args()

    card_id = str(args.card_id).strip()
    try:
        print(layers.describe(card_id))
    except layers.UnknownCard as exc:
        raise SystemExit(str(exc))
    if args.revert:
        removed, failed = revert(card_id)
        if not removed and not failed:
            print('  这张卡没装过包（%s 里没有它的容器）' % mod_dir())
        for name in removed:
            print('  已删除:', name)
        for name, why in failed:
            print('  ! 删不掉:', name, '-', why)
        if removed:
            print('  重开游戏后回到原版卡面')
        return 0
    if args.check:
        return 0
    print()

    picked, by_name = collect(card_id, args)
    items = build_items(card_id, picked, args)
    if not items:
        raise SystemExit('没有要替换的层：给 --bg / --portrait / --small / --extra / --anim off 至少一个')

    out = Path(args.out) if args.out else HERE.parent.parent / 'cache' / 'cards' / card_id
    print('  计划替换 %d 个资源：' % len(items))
    for path in sorted(items):
        print('    -', path.split('Content/')[-1])
    if args.anim == 'off':
        print('  ! --anim off 是共享层：同设计/同变体的其它卡会一起失去动态')

    if args.preview:
        preview(card_id, args, out)
    if args.dry:
        print('  (--dry：不写容器)')
        return 0

    name = args.name or short_name(card_id)
    files, _items = make_container(card_id, {n: v for n, _s, v in picked}, out,
                                   name=name, anim_off=args.anim == 'off',
                                   mirror=not args.no_mirror,
                                   small_fill=resolve_small_fill(
                                       card_id, {n: v for n, _s, v in picked}, args.small_bg),
                                   layout=layout_of(args))
    for f in files:
        print('  %s  %d B' % (f, f.stat().st_size))
    print('  安装：把上面 3 个文件复制到 game\\PesConsole\\Content\\Paks\\~mods\\CardFace\\')
    print('  回滚：删掉这 3 个文件即可')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
