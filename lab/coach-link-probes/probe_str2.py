# -*- coding: utf-8 -*-
r"""Look for Chinese UTF-8 text inside all.str and try simple xors."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'runtime'))
import native_cpk as nc  # noqa: E402

with open(os.path.join(ROOT, 'game', 'cpk', 'dt261_zha_console_win.cpk'), 'rb') as fh:
    cpk = nc.Cpk(fh.read())
data = nc.unwrap(cpk.read('zha/string/all.str'))
print('size', len(data))
probe = '绝代双骄'.encode('utf-8')
print('direct find:', data.find(probe))
probe2 = '大师联赛'.encode('utf-8')
print('direct find 大师联赛:', data.find(probe2))
print('first 256 bytes:', data[:256].hex(' '))
# count utf8 multibyte sequences
mb = sum(1 for b in data if b >= 0x80)
print('bytes >=0x80:', mb, f'{mb/len(data):.2%}')
# find any e4-e9 lead bytes clusters
import re
runs = []
i = 0
while i < len(data):
    if 0xe4 <= data[i] <= 0xe9 and i + 2 < len(data) and 0x80 <= data[i+1] < 0xc0 and 0x80 <= data[i+2] < 0xc0:
        j = i
        while j + 2 < len(data) and 0x80 <= data[j] < 0x100:
            j += 1
        if j - i > 9:
            runs.append((i, j - i, data[i:j].decode('utf-8', 'ignore')[:40]))
            if len(runs) > 8:
                break
        i = j
    i += 1
for r in runs:
    print(r)
