"""卡面自行组合 v0.2：按「底纹 → 人物 → 角标 → 文字」四层拼出整张卡面。

用法：
  python -B work\\ef27-card-tool\\compose_card.py 89135067039781                      # 用设计层缓存 + 官方人物层
  python -B work\\ef27-card-tool\\compose_card.py 89135067039781 --bg 我的底纹.png --portrait 人物.png
  python -B work\\ef27-card-tool\\compose_card.py 89135067039781 --size 512x736 --out xx.png

层来源（按优先级，找不到就跳过）：
  底纹    design-cache\\<卡号>_f01.png      ← 从原生容器取（240×340 BGRA8）
  人物    art-cache\\<卡号>_cardface.png    ← cue4parse 导出的透明底人物层（即 `_l`）
  角标    design-cache\\<卡号>_f09.png      ← 设计层上的日期/角标
  文字    OVR / 位置 / 名字 / 星级（预览用；游戏里这些是运行时画的）
"""
import argparse
import json
import os
import sqlite3
import sys
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = Path(os.environ.get('EF27_GAME_ROOT') or HERE.parents[3])   # 游戏根（发行包由入口设置 EF27_GAME_ROOT）
STUDIO = HERE.parents[4]                                        # 开发树：EF27-Studio
sys.path.insert(0, str(HERE))
import cardface  # noqa: E402

CACHE = Path(os.environ.get('EF27_CARD_ART_CACHE') or (STUDIO / 'src' / 'tools' / 'add-card' / 'art-cache'))
DESIGN = STUDIO / 'src' / 'tools' / 'card-redraw' / '_data' / 'pc1000' / 'design-cache'
SAVE = ROOT / 'data' / 'gateway' / 'my-team.sqlite3'
CANVAS = (240, 340)


def card_info(card_id):
    tmp = ROOT / '.tmp' / 'compose-copy.sqlite3'
    for suffix in ('', '-wal', '-shm'):
        src = SAVE.with_name(SAVE.name + suffix)
        if src.is_file():
            tmp.with_name(tmp.name + suffix).write_bytes(src.read_bytes())
    con = sqlite3.connect('file:%s?mode=ro&immutable=1' % tmp.as_posix(), uri=True)
    row = con.execute('select json from gameplayers where id=? order by serial limit 1',
                      (int(card_id),)).fetchone()
    con.close()
    data = json.loads(row[0]) if row else {}
    names = data.get('_studio_names') or []
    params = data.get('parameters') or []
    return {
        'ovr': data.get('_overall') or '',
        'name': (names[1] if len(names) > 1 else (names[0] if names else '')),
        'rarity': data.get('default_rarity') or '',
        'level': (data.get('level_info') or {}).get('level') or '',
        'card_type': 'Epic',
        'params': params,
    }


def find(card_id, kind, override=None):
    if override:
        return Path(override)
    names = {'bg': '%s_f01.png', 'portrait': '%s_cardface.png', 'extra': '%s_f09.png'}
    for folder in (DESIGN, CACHE):
        path = folder / (names[kind] % card_id)
        if path.is_file():
            return path
    return None


def fit_cover(image, size):
    from PIL import ImageOps
    return ImageOps.fit(image.convert('RGBA'), size, Image.LANCZOS)


def place_portrait(canvas, portrait, scale=1.0, dy=0):
    """人物层按卡高铺满、底部对齐（游戏里人物是整卡画布、贴底）。"""
    w, h = canvas.size
    target_h = int(h * scale)
    target_w = max(1, round(portrait.width * target_h / portrait.height))
    img = portrait.convert('RGBA').resize((target_w, target_h), Image.LANCZOS)
    x = (w - target_w) // 2
    y = h - target_h + dy
    canvas.alpha_composite(img, (x, y))


def draw_text(canvas, info):
    from PIL import ImageDraw
    w, h = canvas.size
    draw = ImageDraw.Draw(canvas)
    ovr = str(info.get('ovr') or '')
    if ovr:
        draw.text((int(0.045 * w), int(0.022 * h)), ovr,
                  font=cardface._font('msyhbd.ttc', max(10, int(0.15 * h))),
                  fill=(255, 255, 255, 255))
    name = (info.get('name') or '')[:20]
    if name:
        draw.text((int(0.5 * w), int(0.955 * h)), name,
                  font=cardface._font('msyhbd.ttc', max(9, int(0.062 * h))),
                  fill=(255, 255, 255, 255), anchor='ms')
    return canvas


def compose(card_id, size=(240, 340), bg=None, portrait=None, extra=None, text=True):
    info = card_info(card_id)
    canvas = Image.new('RGBA', size, (18, 20, 26, 255))

    path = find(card_id, 'bg', bg)
    if path:
        canvas.paste(fit_cover(Image.open(path), size), (0, 0))
        print('底纹：', path.name)
    else:
        print('底纹：无（纯色）')

    path = find(card_id, 'portrait', portrait)
    if path:
        place_portrait(canvas, Image.open(path).convert('RGBA'))
        print('人物：', path.name)
    else:
        print('人物：无')

    path = find(card_id, 'extra', extra)
    if path:
        layer = Image.open(path).convert('RGBA')
        canvas.alpha_composite(layer.resize(size, Image.LANCZOS))
        print('角标：', path.name)

    if text:
        draw_text(canvas, info)
    return canvas, info


def main():
    ap = argparse.ArgumentParser(description='卡面自行组合')
    ap.add_argument('card_id')
    ap.add_argument('--size', default='240x340')
    ap.add_argument('--bg')
    ap.add_argument('--portrait')
    ap.add_argument('--extra')
    ap.add_argument('--no-text', action='store_true')
    ap.add_argument('--out')
    args = ap.parse_args()
    w, h = (int(x) for x in args.size.lower().split('x'))
    img, info = compose(args.card_id, (w, h), args.bg, args.portrait, args.extra, not args.no_text)
    target = Path(args.out) if args.out else HERE / 'composed' / ('%s_%s.png' % (args.card_id, 'x'.join(map(str, (w, h)))))
    target.parent.mkdir(parents=True, exist_ok=True)
    img.save(target)
    print('卡片数据：', {k: v for k, v in info.items() if k != 'params'})
    print('输出：', target, img.size)


if __name__ == '__main__':
    main()
