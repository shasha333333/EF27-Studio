# -*- coding: utf-8 -*-
r"""Look for link-name message ids inside Coach.bin / CoachVariationDetail records."""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'runtime'))
import native_cpk as nc  # noqa: E402

NAME_IDS = {63469: '左右飞翼', 63517: '绝代双骄', 63589: '红蓝飞翼', 63700: '绝代双骄2',
            63774: '红军双翼', 63801: '左右交叉', 63841: '赤红', 63948: '左右飞翼2',
            63977: '两翼齐飞', 64028: '南美连线'}

with open(os.path.join(ROOT, 'game', 'cpk', 'dt870_console_win.cpk'), 'rb') as fh:
    cpk = nc.Cpk(fh.read())

coach = nc.unwrap(cpk.read('common/etc/pesdb/Coach.bin'))
targets = {607162: 'Luis Enrique', 736020: 'Benitez', 933736: 'Ancelotti', 989711: 'Ferguson'}

for i in range(0, len(coach) - 175, 176):
    rec = coach[i:i + 176]
    cid = struct.unpack_from('<Q', rec, 0)[0]
    if cid not in targets:
        continue
    print(f'== {targets[cid]} {cid} at {i:#x}')
    for value, name in NAME_IDS.items():
        for off in range(0, 176 - 3):
            v32 = struct.unpack_from('<I', rec, off)[0]
            if v32 == value:
                print(f'    {name} id={value} as u32 @ +{off:#x}')
        for off in range(0, 176 - 1):
            v16 = struct.unpack_from('<H', rec, off)[0]
            if v16 == value:
                print(f'    {name} id={value} as u16 @ +{off:#x}')

print('\n-- CoachVariationDetail --')
vd = nc.unwrap(cpk.read('common/etc/pesdb/CoachVariationDetail.bin'))
print('size', len(vd), 'records', len(vd) // 72)
for i in range(0, len(vd) - 71, 72):
    rec = vd[i:i + 72]
    hit = [name for value, name in NAME_IDS.items() if struct.pack('<I', value) in rec]
    if hit:
        print(f'  rec {i:#x} hits {hit}')
