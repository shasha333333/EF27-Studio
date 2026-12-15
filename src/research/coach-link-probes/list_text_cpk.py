# -*- coding: utf-8 -*-
r"""List entries of the Chinese/English text cpks and probe for link names."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'runtime'))
import native_cpk as nc  # noqa: E402

for name in ('dt261_zha_console_win.cpk', 'dt261_eng_console_win.cpk', 'dt230_console_win.cpk'):
    with open(os.path.join(ROOT, 'game', 'cpk', name), 'rb') as fh:
        cpk = nc.Cpk(fh.read())
    print(f'== {name}: {len(cpk.files)} entries')
    for n in cpk.files:
        try:
            raw = cpk.read(n)
        except Exception as exc:  # noqa: BLE001
            print('  ERR', n, exc)
            continue
        try:
            data = nc.unwrap(raw)
        except Exception:  # noqa: BLE001
            data = raw
        print(f'  {len(data):>9}  {n}')
