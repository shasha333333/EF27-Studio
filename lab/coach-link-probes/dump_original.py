# -*- coding: utf-8 -*-
r"""Dump CoachLink.bin from the pristine original dt200 cpk."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'runtime'))
import native_cpk as nc  # noqa: E402

path = os.path.join(ROOT, 'data', 'studio', 'pc-native', 'originals', 'dt200_console_all.cpk')
with open(path, 'rb') as fh:
    cpk = nc.Cpk(fh.read())
print('entries', len(cpk.files))
name = 'common/etc/pesdb/CoachLink.bin'
raw = cpk.read(name)
try:
    data = nc.unwrap(raw)
except Exception:  # noqa: BLE001
    data = raw
print('raw', len(raw), 'unwrapped', len(data))
for i in range(0, len(data), 8):
    r = data[i:i + 8]
    lid = r[0] | ((r[1] & 3) << 8)
    print(f'{lid:>5}  {r.hex(" ")}  src_style={r[1] >> 2:<2} tgt_style={r[2] & 31:<2}')
