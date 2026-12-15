# -*- coding: utf-8 -*-
r"""Extract readable UTF-8 strings with offsets from all.str (for link-name block)."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'runtime'))
import native_cpk as nc  # noqa: E402

with open(os.path.join(ROOT, 'game', 'cpk', 'dt261_zha_console_win.cpk'), 'rb') as fh:
    data = nc.unwrap(nc.Cpk(fh.read()).read('zha/string/all.str'))

lo, hi = 0x81000, 0x82600
out = []
i = lo
while i < hi:
    # try to decode a run until NUL
    j = data.find(b'\x00', i)
    if j < 0 or j > hi:
        j = hi
    raw = data[i:j]
    try:
        s = raw.decode('utf-8')
        if any('\u4e00' <= ch <= '\u9fff' for ch in s) and 2 <= len(s) <= 40:
            out.append(f'{i:#08x}\t{s}')
    except UnicodeDecodeError:
        pass
    i = max(j + 1, i + 1)

path = os.path.join(HERE, 'names_block.txt')
with open(path, 'w', encoding='utf-8') as fh:
    fh.write('\n'.join(out))
print('strings:', len(out), '->', path)
