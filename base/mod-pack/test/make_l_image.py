"""生成 _l 验收测试图：512×736，洋红底 + 绿斜纹 + 上下不对称标记（能看出是否翻转/裁切）。"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path('work/ef27-mod-pack/test')
OUT.mkdir(parents=True, exist_ok=True)
W, H = 512, 736
img = Image.new('RGBA', (W, H), (255, 0, 200, 255))
draw = ImageDraw.Draw(img)
for x in range(-H, W, 90):
    draw.line((x, 0, x + H, H), fill=(0, 255, 120, 255), width=22)
font_big = ImageFont.truetype(r'C:\Windows\Fonts\msyhbd.ttc', 220)
font_mid = ImageFont.truetype(r'C:\Windows\Fonts\msyhbd.ttc', 60)
draw.text((W // 2, H // 2 - 40), 'L', font=font_big, fill=(20, 20, 20, 255),
          anchor='mm', stroke_width=10, stroke_fill=(255, 255, 255, 255))
draw.text((W // 2, H // 2 + 130), '512x736', font=font_mid, fill=(20, 20, 20, 255),
          anchor='mm', stroke_width=6, stroke_fill=(255, 255, 255, 255))
draw.rectangle((0, 0, W - 1, H - 1), outline=(0, 0, 0, 255), width=10)
draw.text((W // 2, 40), 'TOP', font=font_mid, fill=(255, 255, 0, 255), anchor='mm')
path = OUT / 'card_l_test.png'
img.save(path)
print(path, path.stat().st_size, 'bytes')
