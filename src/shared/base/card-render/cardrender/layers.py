"""卡面重绘 · 层可用性解析（阶段 1）

只做一件事：给定 14 位卡号，回答「这张卡实际有哪些卡面层、每层写到哪个资源路径、
用哪个模板、能不能换、为什么不能换」。数据来自 `work\\ef27-card-tool\\native-layers.json`
（38,191 张卡的层清单，由 build_index.py 从容器目录索引生成）。

设计约束（实测，2026-11-27）：
  - `Variation2022/<卡号>_`   180×180 列表小图   —— 只有这个路径，0501 卡没有 Thumbnail/Player/ 版本
  - `Variation2022/<卡号>_l`  240×340 透明底人物 —— 只有 11,334 张卡有（0300/0301 没有）
  - `<设计>_f01_<卡号>_`      240×340 底纹      —— 只有 0300/0301/0501 共 1,933 张卡有
  - `<设计>_m01_<卡号>_`      框/遮罩            —— BC7 未解码，不支持
  - 三者同时存在只有 79 张（全 0501）

对外 API：
  load()                  读索引（带缓存）
  card(card_id)           原始条目；卡不在索引里 -> UnknownCard
  slots(card_id)          全部已知槽位，present/editable/reason 都填好
  editable_slots(card_id) 只返回能换的槽位
  anim_layers(card_id)    该卡设计/变体的动态层资源名
  design_of(card_id)      从卡号位域算设计码（bits 40-47），索引没记录时兜底
  describe(card_id)       人读摘要（CLI --check 用）
"""
from pathlib import Path
import json
import os

HERE = Path(__file__).resolve().parent
ROOT = Path(os.environ.get('EF27_GAME_ROOT') or HERE.parents[3])   # 发行包里 addcard 用 EF27_GAME_ROOT 指到游戏根（cue4parse -i 要用）
INDEX = Path(os.environ.get('EF27_CARD_INDEX') or
             (HERE / 'native-layers.json' if (HERE / 'native-layers.json').is_file()
              else HERE / 'native-layers.json'))

# 所有卡面资源都在这个前缀下；路径不带扩展名，模板只提供包结构
CONTENT = 'PesConsole/Content/Assets/ui/Data/Thumbnail/Player/'

# 槽位规格：path 里的 %(design)s / %(card)s 会被替换
SLOTS = [
    dict(name='f01', label='每卡底纹（0300/0301 上是整张卡面，人物已烘入）',
         path='Variation2022/%(design)s_f01_%(card)s_', template='design_f01',
         size=(240, 340), group='design'),
    dict(name='f09', label='日期/活动角标',
         path='Variation2022/%(design)s_f09_%(card)s_', template='design_f01',
         size=(240, 340), group='design'),
    dict(name='m01', label='卡框/遮罩',
         path='Variation2022/%(design)s_m01_%(card)s_', template=None,
         size=None, group='design'),
    dict(name='_l', label='人物大图（240×340 透明底）',
         path='Variation2022/%(card)s_l', template='card_l',
         size=(240, 340), group='person'),
    dict(name='_', label='列表小图（180×180）',
         path='Variation2022/%(card)s_', template='portrait_small',
         size=(180, 180), group='person'),
]

# 不支持的原因（写清楚，UI 直接显示）
REASON_NO_LAYER = '索引里没有这一层：该卡不按这个路径取图，写进去也不显示'
REASON_NO_RESOURCE = '容器里 0 条卡面资源（有卡无图），纹理层无解，只能从数据层（卡号-设计映射）解决'
REASON_M01 = 'm01 是 PF_BC7 且未解码，当前不支持替换'
REASON_SHARED = '该卡没有每卡底纹；卡框/底纹来自共享设计材质，单卡改不了'

_cache = None


class UnknownCard(Exception):
    """卡号不在 native-layers.json 里（= 容器里 0 条卡面资源）。"""


def load():
    global _cache
    if _cache is None:
        if not INDEX.is_file():
            raise SystemExit('缺少 %s，先运行 work\\ef27-card-tool\\build_index.py' % INDEX)
        _cache = json.loads(INDEX.read_text('utf-8'))
    return _cache


def design_of(card_id):
    """bits 40-47 = 设计家族（0x50 -> 0500，0x61 -> 0601）；索引没记录时用它兜底。

    写法是**高位字节两个 nibble 各写两位十进制**（和 `native-card-presets.json` 的
    `design_code`、资源名 `0501_f01_…` 一致），不是把字节当 4 位 hex 打印。
    """
    b = (int(card_id) >> 40) & 0xFF
    return '%02x%02x' % (b >> 4, b & 0xF)


def variant_of(card_id):
    return (int(card_id) >> 28) & 0xFFF


def card(card_id):
    entry = load()['cards'].get(str(card_id))
    if entry is None:
        raise UnknownCard('卡 %s 不在卡面索引里：%s' % (card_id, REASON_NO_RESOURCE))
    return entry


def anim_layers(card_id):
    """该卡会被加载的动态层资源名（设计级 + 本卡变体级），如 '0501_f10_v'。"""
    entry = card(card_id)
    design = entry.get('design') or design_of(card_id)
    variant = str(entry.get('variant') if entry.get('variant') is not None else variant_of(card_id))
    node = load()['anim'].get(design) or {}
    names = list(node.get('design') or [])
    names += list((node.get('variants') or {}).get(variant) or [])
    return names


def slots(card_id):
    """全部已知槽位：present=容器里有没有，editable=我们能不能换，reason=不能换的原因。"""
    entry = card(card_id)
    design = entry.get('design')
    layers = set(entry.get('layers') or [])
    person = set(entry.get('person') or [])
    out = []
    for spec in SLOTS:
        present = spec['name'] in (layers if spec['group'] == 'design' else person)
        slot = dict(spec)
        slot['present'] = present
        slot['path'] = CONTENT + spec['path'] % {
            'design': design or design_of(card_id), 'card': str(card_id)}
        slot['editable'] = False
        slot['reason'] = ''
        if not present:
            slot['reason'] = REASON_SHARED if (spec['name'] == 'f01' and not design) else REASON_NO_LAYER
        elif spec['name'] == 'm01':
            slot['reason'] = REASON_M01
        elif not spec['template']:
            slot['reason'] = '没有可用模板'
        else:
            slot['editable'] = True
        out.append(slot)
    return out


def editable_slots(card_id):
    return [s for s in slots(card_id) if s['editable']]


def describe(card_id):
    entry = card(card_id)
    design = entry.get('design')
    name = '%s / 变体 %s' % (design or '无设计层', entry.get('variant'))
    lines = ['卡 %s → 设计码 %s' % (card_id, name),
             '  动态层: %s' % (', '.join(anim_layers(card_id)) or '-')]
    for s in slots(card_id):
        mark = '可换' if s['editable'] else '不可换'
        lines.append('  [%s] %-4s %-22s %s' % (mark, s['name'], s['label'],
                                               '' if s['editable'] else '(' + s['reason'] + ')'))
    return '\n'.join(lines)


if __name__ == '__main__':
    import sys
    for arg in sys.argv[1:]:
        try:
            print(describe(arg))
        except UnknownCard as exc:
            print(exc)
        print()
