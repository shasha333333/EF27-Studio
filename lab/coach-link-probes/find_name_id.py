# -*- coding: utf-8 -*-
r"""Search cpk entries for the message id of specific link names."""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'runtime'))
import native_cpk as nc  # noqa: E402

IDS = {
    63774: '红军双翼',
    63469: '左右飞翼',
    63517: '绝代双骄',
    63700: '绝代双骄(2)',
    63801: '左右交叉',
    64028: '南美连线',
}


def scan(cpk_name):
    with open(os.path.join(ROOT, 'game', 'cpk', cpk_name), 'rb') as fh:
        cpk = nc.Cpk(fh.read())
    print(f'== {cpk_name}: {len(cpk.files)} entries')
    for entry in cpk.files:
        if not entry.lower().endswith(('.bin', '.csv', '.json', '.txt')):
            continue
        raw = cpk.read(entry)
        try:
            data = nc.unwrap(raw)
        except Exception:  # noqa: BLE001
            data = raw
        for value, name in IDS.items():
            for fmt in ('<I', '<H'):
                pat = struct.pack(fmt, value)
                pos = data.find(pat)
                if pos >= 0:
                    print(f'  {name} id={value} {fmt} in {entry} @ {pos:#x}')
                    break


for name in ('dt870_console_win.cpk', 'dt200_console_all.cpk'):
    scan(name)
