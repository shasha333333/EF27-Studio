# -*- coding: utf-8 -*-
r"""Inspect all.str header around the offset that contains a known string."""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'runtime'))
import native_cpk as nc  # noqa: E402

with open(os.path.join(ROOT, 'game', 'cpk', 'dt261_zha_console_win.cpk'), 'rb') as fh:
    data = nc.unwrap(nc.Cpk(fh.read()).read('zha/string/all.str'))

target = data.find('绝代双骄'.encode('utf-8'))
print('string offset', target, hex(target))
print('context:', data[target - 40:target + 60].decode('utf-8', 'replace'))

# find u32 equal to target offset in header (first 3408 bytes)
hdr = data[:0x2000]
for off in range(0, len(hdr) - 4, 4):
    v = struct.unpack_from('<I', hdr, off)[0]
    if v == target:
        print('header hit at', off, hex(off), 'prev u32s:',
              [struct.unpack_from('<I', hdr, max(0, off - 4 * k))[0] for k in (4, 3, 2, 1)])

count = struct.unpack_from('<I', data, 0)[0]
print('count field', count, hex(count))
# try 12-byte entries
for start in (4, 8):
    print(f'--- entries from {start}:')
    ok = True
    prev_end = 0
    for i in range(6):
        eid, eoff, esz = struct.unpack_from('<III', data, start + i * 12)
        print(f'  {i}: id={eid:#x} off={eoff:#x} size={esz:#x} end={eoff+esz:#x}')
