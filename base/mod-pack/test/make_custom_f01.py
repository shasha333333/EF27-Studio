"""自制底纹（卡面背景层 f01）：240×340，深蓝紫渐变 + 菱形格 + 暗角。"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

W, H = 240, 340
OUT = Path('work/ef27-mod-pack/test')
OUT.mkdir(parents=True, exist_ok=True)

img = Image.new('RGBA', (W, H), (0, 0, 0, 255))
draw = ImageDraw.Draw(img)

# 竖向渐变：上深紫、下深蓝
top, bottom = (46, 18, 74), (12, 26, 56)
for y in range(H):
    t = y / (H - 1)
    draw.line((0, y, W, y), fill=tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3)) + (255,))

# 斜向亮带
band = Image.new('RGBA', (W, H), (0, 0, 0, 0))
bd = ImageDraw.Draw(band)
for x in range(-H, W, 46):
    bd.line((x, 0, x + H, H), fill=(120, 90, 255, 40), width=16)
img.alpha_composite(band)

# 菱形网格
grid = Image.new('RGBA', (W, H), (0, 0, 0, 0))
gd = ImageDraw.Draw(grid)
step = 34
for y in range(-step, H + step, step):
    for x in range(-step, W + step, step):
        gd.polygon([(x, y - step // 2), (x + step // 2, y), (x, y + step // 2), (x - step // 2, y)],
                   outline=(150, 200, 255, 26))
img.alpha_composite(grid)

# 顶部与底部压暗（给 OVR / 名字留位置）
shade = Image.new('RGBA', (W, H), (0, 0, 0, 0))
sd = ImageDraw.Draw(shade)
for y in range(H):
    edge = min(y, H - 1 - y) / (H * 0.22)
    if edge < 1:
        sd.line((0, y, W, y), fill=(0, 0, 0, int(110 * (1 - edge))))
img.alpha_composite(shade)

img = img.filter(ImageFilter.GaussianBlur(0.4))
path = OUT / 'custom_f01.png'
img.save(path)
print(path, path.stat().st_size, 'bytes')
