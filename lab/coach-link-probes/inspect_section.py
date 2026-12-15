# -*- coding: utf-8 -*-
r"""Inspect the all.str section that holds link names: find per-string ids."""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'runtime'))
import native_cpk as nc  # noqa: E402

with open(os.path.join(ROOT, 'game', 'cpk', 'dt261_zha_console_win.cpk'), 'rb') as fh:
    cpk = nc.Cpk(fh.read())
data = nc.unwrap(cpk.read('zha/string/all.str'))

SOFF, SSIZE = 0x80A30, 0x116F
target = data.find('红军双翼'.encode('utf-8'))
print('target', hex(target), 'rel', hex(target - SOFF))

print('--- section head ---')
for off in range(SOFF, SOFF + 128, 16):
    chunk = data[off:off + 16]
    print(f'{off:06x}  ' + ' '.join(f'{b:02x}' for b in chunk))

# look for 32-bit values equal to target or target-SOFF inside the section
for pattern, label in ((target, 'abs'), (target - SOFF, 'rel')):
    hits = []
    for off in range(SOFF, target):
        if off + 4 <= len(data) and struct.unpack_from('<I', data, off)[0] == pattern:
            hits.append(off)
    print(label, [hex(h) for h in hits[:10]])
