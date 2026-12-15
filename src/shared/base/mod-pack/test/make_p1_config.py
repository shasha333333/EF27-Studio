"""生成 P1 验收配置：技能图标（非头像）+ 存档里所有有原生图的教练头像。"""
import json
import re
import sqlite3
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

BASE = Path('work/ef27-mod-pack')
TEST = BASE / 'test'

# 1) 180×180 教练测试图
img = Image.new('RGBA', (180, 180), (255, 0, 200, 255))
draw = ImageDraw.Draw(img)
for x in range(-180, 180, 40):
    draw.line((x, 0, x + 180, 180), fill=(0, 255, 120, 255), width=10)
font = ImageFont.truetype(r'C:\Windows\Fonts\msyhbd.ttc', 46)
draw.text((90, 90), 'P1', font=font, fill=(20, 20, 20, 255), anchor='mm',
          stroke_width=4, stroke_fill=(255, 255, 255, 255))
img.save(TEST / 'coach180.png')

# 2) 原生教练图路径
native = {}
for listing in Path('.tmp/idx').glob('*.txt'):
    for line in listing.read_text('utf-8', 'replace').splitlines():
        if 'Symbol/Coach/' not in line:
            continue
        path = line.split()[-1]
        m = re.search(r'Symbol/Coach/(?:Variation/)?(coach_(\d+)_)\.uasset$', path)
        if m:
            native.setdefault(m.group(2), []).append('/Game/Assets/ui/Data/Symbol/Coach/' + path.split('Symbol/Coach/')[-1][:-7])

# 3) 存档里的教练
con = sqlite3.connect('file:.tmp/coach-copy.sqlite3?mode=ro&immutable=1', uri=True)
owned = {str(r[0]) for r in con.execute('select coach_id from coaches')}

items = [
    {'path': '/Game/Assets/ui/Data/Thumbnail/Skill/Tex2160/Skill_OneTouchPass',
     'image': 'skill2160.png', 'template': 'skill2160'},
    {'path': '/Game/Assets/ui/Data/Thumbnail/Skill/Tex1080/Skill_OneTouchPass',
     'image': 'skill1080.png', 'template': 'skill1080'},
]
coach_count = 0
for cid in sorted(owned):
    for path in native.get(cid, []):
        items.append({'path': path, 'image': 'coach180.png', 'template': 'coach'})
        coach_count += 1

config = {'name': 'ZZP1Test_P', 'out': '../out', 'items': items}
(TEST / 'p1-coach.json').write_text(json.dumps(config, ensure_ascii=False, indent=1), encoding='utf-8')
print('条目 %d（技能 2 + 教练 %d），教练人数 %d' % (len(items), coach_count, len(owned)))
print('原始贴图约 %.1f MB' % ((2 * 1152 * 648 * 4 + coach_count * 180 * 180 * 4) / 1e6))
