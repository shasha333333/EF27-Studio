# -*- coding: utf-8 -*-
r"""Check whether Coach.bin (dt200/dt870) contains our coach ids and their ability slots."""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'runtime'))
import native_cpk as nc  # noqa: E402

TARGETS = {933736, 607162, 736020, 989711, 17609097478250, 790001, 790002, 821220, 638557, 700226, 703538}
for cpkname in ('dt870_console_win.cpk', 'dt200_console_all.cpk'):
    with open(os.path.join(ROOT, 'game', 'cpk', cpkname), 'rb') as fh:
        cpk = nc.Cpk(fh.read())
    data = nc.unwrap(cpk.read('common/etc/pesdb/Coach.bin'))
    print(f'== {cpkname}: {len(data)} bytes, {len(data)/176:.0f} records of 176')
    found = 0
    for i in range(0, len(data) - 176 + 1, 176):
        rec = data[i:i + 176]
        cid = struct.unpack_from('<Q', rec, 8)[0]
        if cid in TARGETS:
            found += 1
            v = int.from_bytes(rec, 'little')
            slots = [(v >> b) & 0x3FF for b in (160, 148, 128, 138)]
            print(f'  id={cid} offset={i} slots={slots}  name={rec[24:64].split(b"\x00")[0].decode("utf-8","replace")}')
    print('  found', found)
