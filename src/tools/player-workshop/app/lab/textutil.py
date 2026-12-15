# -*- coding: utf-8 -*-
"""名字/文本 → Player.bin 可用的 ASCII。

用户不需要自己把中文/重音字符转成拼音：写入前统一在这里做规范化。
中文（CJK）没有内置拼音表，无法自动转写时退化为调用方给的 fallback（例如 PLAYER<person>）；
有 ASCII 部分时保留 ASCII 部分（"张 San" → "San"）。
"""
import re
import unicodedata

_EXTRA = {
    'ß': 'ss', 'æ': 'ae', 'Æ': 'AE', 'ø': 'o', 'Ø': 'O', 'œ': 'oe', 'Œ': 'OE',
    'ł': 'l', 'Ł': 'L', 'đ': 'd', 'Đ': 'D', 'þ': 'th', 'Þ': 'TH',
    '“': '"', '”': '"', '‘': "'", '’': "'", '–': '-', '—': '-', '…': '...',
    '　': ' ',
}
_ALLOWED = re.compile(r"[^A-Za-z0-9 .,'\-]")


def ascii_name(value, fallback='PLAYER'):
    """尽力把人名转成纯 ASCII；空结果用 fallback。返回去除首尾空白、≤60 字符。"""
    text = str(value or '').strip()
    if not text:
        return fallback
    text = ''.join(_EXTRA.get(ch, ch) for ch in text)
    text = unicodedata.normalize('NFKD', text)
    text = ''.join(ch for ch in text if not unicodedata.combining(ch))
    text = ''.join(ch if ord(ch) < 128 else ' ' for ch in text)
    text = _ALLOWED.sub('', text)
    text = re.sub(r'\s+', ' ', text).strip(' .-\t')
    text = text[:60].strip()
    return text or fallback


def ascii_short(name, fallback='PLAYER'):
    """短名：优先用已 ASCII 化的名字大写截断。"""
    value = ascii_name(name, fallback=fallback)
    return (value.upper()[:20] or fallback)
