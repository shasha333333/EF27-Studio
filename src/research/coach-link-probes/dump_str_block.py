# -*- coding: utf-8 -*-
r"""Dump the coach-link name block from all.str to a UTF-8 text file."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'runtime'))
import native_cpk as nc  # noqa: E402

with open(os.path.join(ROOT, 'game', 'cpk', 'dt261_zha_console_win.cpk'), 'rb') as fh:
    data = nc.unwrap(nc.Cpk(fh.read()).read('zha/string/all.str'))

start, end = 0x81000, 0x84000
blob = data[start:end]
lines = []
pos = start
i = 0
while i < len(blob):
    j = blob.find(b'\x00', i)
    if j < 0:
        j = len(blob)
    raw = blob[i:j]
    if raw:
        try:
            s = raw.decode('utf-8')
        except UnicodeDecodeError:
            s = '<bin ' + raw[:24].hex(' ') + '>'
        lines.append(f'{start + i:#08x}\t{s}')
    i = j + 1

out = os.path.join(HERE, 'allstr_block.txt')
with open(out, 'w', encoding='utf-8') as fh:
    fh.write('\n'.join(lines))
print('wrote', out, len(lines), 'strings')
print('first:', lines[0][:120] if lines else '')
print('last:', lines[-1][:120] if lines else '')
