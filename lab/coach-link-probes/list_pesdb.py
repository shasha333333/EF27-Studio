# -*- coding: utf-8 -*-
r"""List all common/etc/pesdb entries and sizes in dt200/dt870 (read-only)."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'runtime'))
import native_cpk as nc  # noqa: E402


def load(name):
    with open(os.path.join(ROOT, 'game', 'cpk', name), 'rb') as fh:
        return nc.Cpk(fh.read())


for cpkname in ('dt200_console_all.cpk', 'dt870_console_win.cpk'):
    cpk = load(cpkname)
    print(f'##### {cpkname}: {len(cpk.files)} entries')
    names = [n for n in cpk.files if 'pesdb' in n.lower()]
    for n in sorted(names):
        try:
            size = len(cpk.read(n))
        except Exception as exc:  # noqa: BLE001
            size = f'ERR {exc}'
        print(f'  {size!s:>12}  {n}')
