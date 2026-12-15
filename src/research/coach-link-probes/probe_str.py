# -*- coding: utf-8 -*-
r"""Probe .str text files inside dt261 cpks."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'runtime'))
import native_cpk as nc  # noqa: E402

for name in ('dt261_zha_console_win.cpk', 'dt261_eng_console_win.cpk'):
    with open(os.path.join(ROOT, 'game', 'cpk', name), 'rb') as fh:
        cpk = nc.Cpk(fh.read())
    for entry in cpk.files:
        raw = cpk.read(entry)
        try:
            data = nc.unwrap(raw)
        except Exception:  # noqa: BLE001
            data = raw
        if entry.endswith('.str'):
            print(f'{name} {entry}: raw={len(raw)} unwrap={len(data)} head={data[:48].hex(" ")}')
            print('  ascii:', ''.join(chr(b) if 32 <= b < 127 else '.' for b in data[:96]))
