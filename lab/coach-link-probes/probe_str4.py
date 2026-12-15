# -*- coding: utf-8 -*-
r"""Inspect all.str header around a known string offset; ASCII-safe output."""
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
ctx = data[target - 48:target + 80]
print('context hex:', ctx.hex(' '))
print('utf8 len around:', len(ctx.decode('utf-8', 'replace')))

hdr = data[:0x2000]
hits = [off for off in range(0, len(hdr) - 4) if struct.unpack_from('<I', hdr, off)[0] == target]
print('u32 hits for offset:', hits)

count = struct.unpack_from('<I', data, 0)[0]
print('count field', count, hex(count))
for start in (4, 8):
    print(f'--- 12-byte entries from {start}:')
    for i in range(5):
        eid, eoff, esz = struct.unpack_from('<III', data, start + i * 12)
        print(f'  {i}: id={eid:#x} off={eoff:#x} size={esz:#x} end={eoff + esz:#x}')
print('--- 8-byte entries from 4:')
for i in range(8):
    a, b = struct.unpack_from('<II', data, 4 + i * 8)
    print(f'  {i}: {a:#x} {b:#x}')
