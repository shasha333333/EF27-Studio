# -*- coding: utf-8 -*-
"""PlayerAppearance.bin 64 B/条 的字段读写（作者工具 107 字段表，2026-12-13 导出）。

字段表：`appearance-fields.json`，每行 `[分类, 字节, 位偏移, 宽度, 标志, 名称]`；
绝对 bit = 字节*8 + 位偏移（从块首字节算，字节 0..63）。LSB-first。

用法：
    from appearance import read, write, default_block, FIELDS
    read(block)               -> {key: value}
    write(block, {'hair_color_r': 40})   -> bytes
"""
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.dirname(HERE)
PROJECT = os.path.dirname(APP)
TABLE = os.path.join(PROJECT, 'appearance-fields.json')
DEFAULT = os.path.join(APP, 'data', 'appearance-default.json')
SIZE = 64
HEADER = 8          # +0 u32 卡号低 32 / +4 u32 (style<<8)|(agent>>4)


def _key(name):
    en = re.sub(r'[^\x20-\x7E]', ' ', name).strip()
    return re.sub(r'[^a-z0-9]+', '_', en.lower()).strip('_') or 'field'


def _load():
    raw = open(TABLE, 'rb').read().decode('utf-8-sig', 'replace')
    out = {}
    for cat, byte, bit, width, flag, name in json.loads(raw):
        key = _key(name)
        out[key] = (int(byte) * 8 + int(bit), int(width), cat, name)
    return out


FIELDS = _load()


def _get(buf, bit, width):
    return (int.from_bytes(buf, 'little') >> bit) & ((1 << width) - 1)


def _set(buf, bit, width, value):
    b = bytearray(buf)
    for k in range(width):
        pos = bit + k
        off, mask = pos // 8, 1 << (pos % 8)
        if (value >> k) & 1:
            b[off] |= mask
        else:
            b[off] &= ~mask
    return bytes(b)


def read(block):
    return {key: _get(block, bit, width) for key, (bit, width, _, _) in FIELDS.items()}


def write(block, edits):
    out = bytes(block)
    for key, value in (edits or {}).items():
        if key not in FIELDS:
            raise RuntimeError('未知外观字段：%s' % key)
        bit, width, _, _ = FIELDS[key]
        out = _set(out, bit, width, int(value))
    return out


def block_with_header(card_id, style, agent):
    """空白块 + +0/+4 头。"""
    b = bytearray(SIZE)
    b[0:4] = (int(card_id) & 0xFFFFFFFF).to_bytes(4, 'little')
    b[4:8] = (((int(style) & 0xFF) << 8) | ((int(agent) >> 4) & 0xFF)).to_bytes(4, 'little')
    return bytes(b)


def default_block():
    """随工具发布的默认外观档（整块 hex）；没有就返回全 0 块。"""
    try:
        with open(DEFAULT, encoding='utf-8') as fh:
            doc = json.load(fh)
        data = bytes.fromhex(doc['hex'])
        if len(data) == SIZE:
            return data
    except (OSError, ValueError, KeyError):
        pass
    return bytes(SIZE)


def save_default(block, source_card=None):
    doc = {'source_card': source_card, 'hex': bytes(block).hex()}
    os.makedirs(os.path.dirname(DEFAULT), exist_ok=True)
    with open(DEFAULT, 'w', encoding='utf-8') as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=2)
    return doc
