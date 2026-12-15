# -*- coding: utf-8 -*-
r"""Search the zha all.str for a name and print neighbours."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'runtime'))
import native_cpk as nc  # noqa: E402

with open(os.path.join(ROOT, 'game', 'cpk', 'dt261_zha_console_win.cpk'), 'rb') as fh:
    data = nc.unwrap(nc.Cpk(fh.read()).read('zha/string/all.str'))

needle = '心有灵犀'.encode('utf-8')
i = data.find(needle)
print('find:', i)
if i < 0:
    # try without exact
    pass
else:
    lo = max(0, i - 200)
    hi = min(len(data), i + 200)
    chunk = data[lo:hi]
    parts = chunk.split(b'\x00')
    for p in parts:
        try:
            s = p.decode('utf-8')
        except UnicodeDecodeError:
            continue
        print(' ', repr(s))
