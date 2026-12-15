# -*- coding: utf-8 -*-
r"""Parse the link-name section of all.str into (id, len, flags, offset, text)."""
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

SOFF = 0x80A30
count = struct.unpack_from('<I', data, SOFF)[0]
print('section count', count)
rows = []
for i in range(count):
    off = SOFF + 8 + i * 12
    eid, ln, flags, roff = struct.unpack_from('<IHHI', data, off)
    text = data[SOFF + roff:SOFF + roff + ln]
    try:
        s = text.decode('utf-8')
    except UnicodeDecodeError:
        s = text.hex()
    rows.append((eid, ln, flags, roff, s))

for r in rows[-25:]:
    print(f'id={r[0]:>5} len={r[1]:>3} flags={r[2]:>2} off={r[3]:#06x} {r[4]}')

print('\n红军双翼 entry:')
for r in rows:
    if r[4] == '红军双翼':
        print(f'id={r[0]} len={r[1]} flags={r[2]} off={r[3]:#06x}')
