# -*- coding: utf-8 -*-
r"""给实验卡生成 5 张占位立绘 + pack.py 配置（10 个资源：2 目录 × 5 层）。

尺寸按工坊卡实测：_/_b/_m = 180×180，_l = 512×736，f = 512×512。
产出：_data\art\*.png、_data\mod.json
"""
import json
import os

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, '_data')
ART = os.path.join(DATA, 'art')
CARD = 89055610056649
TEXT = 'TEST'

LAYERS = (
    ('_', 180, 180, (32, 64, 160, 255)),
    ('_b', 180, 180, (24, 48, 120, 255)),
    ('_m', 180, 180, (40, 80, 200, 255)),
    ('_l', 512, 736, (16, 32, 96, 255)),
    ('f', 512, 512, (12, 24, 72, 255)),
)


def main():
    os.makedirs(ART, exist_ok=True)
    for name, w, h, color in LAYERS:
        img = Image.new('RGB', (w, h), color)
        d = ImageDraw.Draw(img)
        d.rectangle([0, 0, w - 1, h - 1], outline=(255, 255, 255), width=max(2, w // 60))
        d.text((w // 2 - 18, h // 2 - 6), TEXT, fill=(255, 255, 255))
        img.save(os.path.join(ART, '%s%s.png' % (CARD, name)))

    items = []
    for folder in ('', 'Variation2022/'):
        for name, w, h, _c in LAYERS:
            big = name in ('_l', 'f')
            items.append({
                'path': '/Game/Assets/ui/Data/Thumbnail/Player/%s%s%s.uasset' % (folder, CARD, name),
                'image': 'art/%s%s.png' % (CARD, name),
                'template': 'portrait_large' if big else 'portrait_small',
                'size': [w, h],
                'fit': 'cover',
            })
    cfg = {'name': 'WSTEST_P', 'out': 'out', 'items': items}
    with open(os.path.join(DATA, 'mod.json'), 'w', encoding='utf-8') as fh:
        json.dump(cfg, fh, ensure_ascii=False, indent=1)
    print('png', len(LAYERS), 'items', len(items), '->', os.path.relpath(os.path.join(DATA, 'mod.json'), HERE))


if __name__ == '__main__':
    main()
