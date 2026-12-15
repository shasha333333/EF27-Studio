"""BT 缺图卡探针：三条候选路径各写一个不同颜色的标记，看游戏读哪条。"""
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path('work/ef27-mod-pack/test')
OUT.mkdir(parents=True, exist_ok=True)
FONT = r'C:\Windows\Fonts\msyhbd.ttc'


def make(size, color, label, path):
    img = Image.new('RGBA', size, color + (255,))
    draw = ImageDraw.Draw(img)
    for y in range(0, size[1], 40):
        draw.line((0, y, size[0], y), fill=(0, 0, 0, 70), width=6)
    font = ImageFont.truetype(FONT, max(20, size[1] // 6))
    draw.text((size[0] // 2, size[1] // 2), label, font=font, fill=(255, 255, 255, 255),
              anchor='mm', stroke_width=6, stroke_fill=(0, 0, 0, 255))
    img.save(path)
    return path


items = [
    # 1) 这张卡自己的底纹层（原本不存在，我们补）
    ('/Game/Assets/ui/Data/Thumbnail/Player/Variation2022/0501_f01_89138019852950_',
     make((240, 340), (220, 30, 30), 'F01', OUT / 'probe_f01.png'), 'design_f01'),
    # 2) 这张卡自己的大图人物层
    ('/Game/Assets/ui/Data/Thumbnail/Player/Variation2022/89138019852950_l',
     make((240, 340), (30, 180, 60), 'L', OUT / 'probe_l.png'), 'card_l'),
    # 3) 回退到基础球员（156310 = Elkan Baggott）的小图
    ('/Game/Assets/ui/Data/Thumbnail/Player/156310_',
     make((180, 180), (40, 90, 230), 'BASE', OUT / 'probe_base.png'), 'portrait_small'),
]

config = {'name': 'ProbeBT_P', 'out': '../out', 'items': [
    {'path': path, 'image': str(img.name), 'template': tmpl} for path, img, tmpl in items]}
# image 相对配置文件目录：把图也放到 test 目录（本来就在）
Path('work/ef27-mod-pack/test/p6-probe-bt.json').write_text(
    json.dumps(config, ensure_ascii=False, indent=1), encoding='utf-8')
print(json.dumps(config, ensure_ascii=False, indent=1))
