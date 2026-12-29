"""ef27 养成版 · 卡号（player_id）解析 / 还原。

位域（2026-11-29 用存档 15,447 张实测，15,440 张可无损还原）：

    bit  0..27  person   球员号（实际最大 84,062,387 → 27 位）
    bit 28..39  agent    期次/设计编号 0..4095（0x50 一族打满 4095）
    bit 40..47  style    卡种字节：高 nibble=系列，低 nibble=子类
    bit 48      extra    目前只有 7 张卡置位（名单见下），含义未明；解码不受影响
    bit 49+     未用

用法：
    python -B parse_card_id.py 52912923519041 52913191907177
"""
import sys

CARD_TYPES = {
    0x00: 'Standard', 0x10: 'Legendary',
    0x30: 'Trending-POTW', 0x31: 'Trending-POTM',
    0x32: 'Trending-POTS', 0x33: 'Trending-POTD',
    0x40: 'Featured', 0x50: 'Epic', 0x51: 'Epic-BigTime',
    0x60: 'Highlight', 0x61: 'Highlight-ShowTime',
}


def parse_card_id(card_id):
    """卡号 → 各字段。design 形如 '0501' / '0300'（= 资源名里的设计码）。"""
    cid = int(str(card_id).strip())
    style = (cid >> 40) & 0xFF
    agent = (cid >> 28) & 0xFFF
    return {
        'card_id': cid,
        'style': style,                                  # 卡种字节
        'card_type': CARD_TYPES.get(style, 'UNKNOWN'),    # 游戏内显示名
        'design': '0%x0%x' % (style >> 4, style & 0xF),   # 0500 / 0501 / 0601 ...
        'agent': agent,                                  # 期次
        'person': cid & 0xFFFFFFF,                       # 球员号
        'extra': cid >> 48,                              # 0，只有 7 张卡是 1
    }


def make_card_id(style, agent, person, extra=0):
    """各字段 → 卡号（parse_card_id 的逆运算）。"""
    return (int(extra) << 48) | (int(style) << 40) | (int(agent) << 28) | (int(person) & 0xFFFFFFF)


def design_code(card_id):
    """只取设计码字符串，如 '0501'。"""
    return parse_card_id(card_id)['design']


if __name__ == '__main__':
    ids = sys.argv[1:] or ['52912923519041']
    for s in ids:
        d = parse_card_id(s)
        back = make_card_id(d['style'], d['agent'], d['person'], d['extra'])
        print('%(card_id)d  style=0x%(style)02x %(card_type)-18s design=%(design)s '
              'agent=%(agent)-4d person=%(person)-9d extra=%(extra)d  还原%(back_ok)s'
              % dict(d, back_ok='OK' if back == d['card_id'] else 'FAIL'))
