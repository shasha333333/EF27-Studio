"""生成 P1 验收用的测试图（一眼能认出来的洋红底 + 斜纹 + 大字）。"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path('work/ef27-mod-pack/test')
OUT.mkdir(parents=True, exist_ok=True)

font_path = Path(r'C:\Windows\Fonts\msyhbd.ttc')


def make(w, h, label):
    img = Image.new('RGBA', (w, h), (255, 0, 200, 255))
    draw = ImageDraw.Draw(img)
    for x in range(-h, w, 96):
        draw.line((x, 0, x + h, h), fill=(0, 255, 120, 255), width=26)
    size = int(h * 0.42)
    font = ImageFont.truetype(str(font_path), size) if font_path.is_file() else ImageFont.load_default()
    draw.text((w // 2, h // 2), label, font=font, fill=(20, 20, 20, 255), anchor='mm',
              stroke_width=6, stroke_fill=(255, 255, 255, 255))
    draw.rectangle((0, 0, w - 1, h - 1), outline=(0, 0, 0, 255), width=8)
    return img


for w, h, name in ((1152, 648, 'skill2160.png'), (576, 324, 'skill1080.png')):
    path = OUT / name
    make(w, h, 'P1 TEST').save(path)
    print(path, path.stat().st_size, 'bytes')
