"""从容器目录索引生成卡面层清单：work\\ef27-card-tool\\native-layers.json

输入：`.tmp\\idx\\*.txt`（retoc list --path 的产物）或任意同样格式的文件
输出：{"cards": {卡号: {design, variant, layers, person, anim}}}
"""
import json
import re
from collections import defaultdict
from pathlib import Path

IDX = Path('.tmp/idx')
OUT = Path(__file__).resolve().parent.parent.parent / 'work' / 'ef27-base' / 'card-render' / 'cardrender' / 'native-layers.json'

PERCARD = re.compile(r'Variation2022/(\d{4})_([a-z]\d{2})_(\d+)_\.uasset$')
PERSON = re.compile(r'(?:Variation2022/|Thumbnail/Player/)(\d+)(_l|_|f)\.uasset$')
ANIM = re.compile(r'Variation2022/(\d{4})_(\d+)?_?([a-z]\d{2})_(v|lim)\.uasset$')

cards = defaultdict(lambda: {'design': None, 'variant': None, 'layers': set(),
                             'person': set()})
anim_design = defaultdict(set)
anim_variant = defaultdict(lambda: defaultdict(set))


def variant_of(card_id):
    return (int(card_id) >> 28) & 0xFFF


for listing in sorted(IDX.glob('*.txt')):
    for line in listing.read_text('utf-8', 'replace').splitlines():
        if not line.strip():
            continue
        parts = line.split()
        path = parts[-1]
        if 'Thumbnail/Player/' not in path:
            continue
        m = PERCARD.search(path)
        if m:
            design, layer, cid = m.groups()
            entry = cards[cid]
            entry['design'] = design
            entry['variant'] = variant_of(cid)
            entry['layers'].add(layer)
            continue
        m = PERSON.search(path)
        if m:
            cid, suffix = m.groups()
            cards[cid]['person'].add(suffix)
            continue
        m = ANIM.search(path)
        if m:
            design, variant, layer, kind = m.groups()
            if variant:
                anim_variant[design][variant].add('%s_%s_%s_%s' % (design, variant, layer, kind))
            else:
                anim_design[design].add('%s_%s_%s' % (design, layer, kind))
            continue

payload = {'cards': {}, 'anim': {}, 'note': 'layers=每卡设计层；person=人物层；anim=动态层（design 级 + 变体级）'}
for cid, entry in cards.items():
    payload['cards'][cid] = {
        'design': entry['design'],
        'variant': entry['variant'],
        'layers': sorted(entry['layers']),
        'person': sorted(entry['person']),
    }
for design in sorted(set(anim_design) | set(anim_variant)):
    payload['anim'][design] = {
        'design': sorted(anim_design[design]),
        'variants': {v: sorted(names) for v, names in anim_variant[design].items()},
    }
payload['note'] = 'layers=每卡设计层；person=人物层；anim.design=设计级动态层；anim.variants=变体级动态层'

OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(json.dumps(payload, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
print('卡 %d 张，设计码 %d 个，输出 %s (%.1f KB)' % (
    len(payload['cards']), len(payload['anim']), OUT, OUT.stat().st_size / 1024))
for design in sorted(payload['anim']):
    total = sum(len(v) for v in payload['anim'][design].values())
    print('  %s 动态层 %d 条（变体 %d 个）' % (design, total, len(payload['anim'][design])))
