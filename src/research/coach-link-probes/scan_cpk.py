# -*- coding: utf-8 -*-
r"""List CPK entries matching coach/link across all game cpk files (read-only)."""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'runtime'))
import native_cpk as nc  # noqa: E402

pat = re.compile(sys.argv[1] if len(sys.argv) > 1 else r'coach|link', re.I)
cpkdir = os.path.join(ROOT, 'game', 'cpk')

for fn in sorted(os.listdir(cpkdir)):
    if not fn.lower().endswith('.cpk'):
        continue
    path = os.path.join(cpkdir, fn)
    try:
        with open(path, 'rb') as fh:
            cpk = nc.Cpk(fh.read())
    except Exception as exc:  # noqa: BLE001
        print(f'!! {fn}: {exc}')
        continue
    hits = [n for n in cpk.files if pat.search(n)]
    print(f'== {fn}: {len(cpk.files)} entries, {len(hits)} hits')
    for n in hits:
        print('   ', n)
