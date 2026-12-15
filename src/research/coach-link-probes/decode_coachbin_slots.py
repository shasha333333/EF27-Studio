# -*- coding: utf-8 -*-
r"""Decode ability slots for our coaches from dt870 Coach.bin and compare with the save."""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'runtime'))
import native_cpk as nc  # noqa: E402

TARGETS = {607162: [720, 856, 8, 565], 736020: [728, 282, 817, 750],
           933736: [944, 111, 493, 924], 989711: [168, 891, 953, 777]}

with open(os.path.join(ROOT, 'game', 'cpk', 'dt870_console_win.cpk'), 'rb') as fh:
    cpk = nc.Cpk(fh.read())
data = nc.unwrap(cpk.read('common/etc/pesdb/Coach.bin'))
for i in range(0, len(data) - 175, 176):
    rec = data[i:i + 176]
    cid = struct.unpack_from('<Q', rec, 0)[0]
    if cid in TARGETS:
        v = int.from_bytes(rec, 'little')
        slots10 = [(v >> b) & 0x3FF for b in (160, 148, 128, 138)]
        slots8 = [(v >> b) & 0xFF for b in (160, 148, 128, 137)]
        print(f'id={cid} rec={i} save={TARGETS[cid]} 10bit={slots10} 8bit(160/148/128/137)={slots8}')
