# -*- coding: utf-8 -*-
r"""Parse all.str index, find the message id of 红军双翼, then hunt that id in other files."""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'runtime'))
import native_cpk as nc  # noqa: E402


def load(cpk_name, entry):
    with open(os.path.join(ROOT, 'game', 'cpk', cpk_name), 'rb') as fh:
        cpk = nc.Cpk(fh.read())
    raw = cpk.read(entry)
    try:
        return nc.unwrap(raw)
    except Exception:  # noqa: BLE001
        return raw


data = load('dt261_zha_console_win.cpk', 'zha/string/all.str')
count = struct.unpack_from('<I', data, 0)[0]
print('count', count, 'size', len(data))

entries = []
for i in range(count):
    off = 4 + i * 12
    if off + 12 > len(data):
        break
    eid, eoff, esize = struct.unpack_from('<III', data, off)
    entries.append((eid, eoff, esize))
print('parsed', len(entries), 'first', entries[:3], 'last', entries[-3:])
print('max end', max(o + s for _, o, s in entries))

target = data.find('红军双翼'.encode('utf-8'))
print('target offset', hex(target))
for eid, eoff, esize in entries:
    if eoff <= target < eoff + esize:
        print(f'inside section id={eid} ({eid:#x}) off={eoff:#x} size={esize:#x} '
              f'rel={target - eoff:#x}')
        break
else:
    print('not inside any indexed section')
