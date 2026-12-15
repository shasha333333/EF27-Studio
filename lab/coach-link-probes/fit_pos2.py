# -*- coding: utf-8 -*-
r"""Brute-force bit windows for position count and position id fields."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'runtime'))
import native_cpk as nc  # noqa: E402

TPL = json.load(open(os.path.join(ROOT, 'studio', 'pc-resources', 'native-coach-links.json'), encoding='utf-8'))
templates = {t['template_id']: t for t in TPL['templates']}
with open(os.path.join(ROOT, 'game', 'cpk', 'dt200_console_all.cpk'), 'rb') as fh:
    data = nc.unwrap(nc.Cpk(fh.read()).read('common/etc/pesdb/CoachLink.bin'))
vals = {}
for i in range(0, len(data), 8):
    r = data[i:i + 8]
    vals[r[0] | ((r[1] & 3) << 8)] = int.from_bytes(r, 'little')

fields = {
    'sp_count': lambda t: len(t['source_positions']),
    'tp_count': lambda t: len(t['target_positions']),
    'sp1': lambda t: t['source_positions'][0],
    'sp2': lambda t: t['source_positions'][1] if len(t['source_positions']) > 1 else 0,
    'tp1': lambda t: t['target_positions'][0],
    'tp2': lambda t: t['target_positions'][1] if len(t['target_positions']) > 1 else 0,
}

for name, fn in fields.items():
    want = {tid: fn(t) for tid, t in templates.items()}
    hits = []
    for width in range(1, 8):
        mask = (1 << width) - 1
        for off in range(0, 65 - width):
            if all(((vals[t] >> off) & mask) == want[t] for t in want):
                hits.append((off, width))
    print(f'{name}: {hits}')

# also maybe positions stored as 1-based nibble shifted; show sp1-vs-bits table
for tid in range(1, 33):
    t = templates[tid]
    print(f'{tid:>3} b3={vals[tid]>>24 & 255:>3} b4={vals[tid]>>32 & 255:>3} '
          f'b5={vals[tid]>>40 & 255:>3} b6={vals[tid]>>48 & 255:>3} '
          f'b2hi={vals[tid]>>21 & 7} sp={t["source_positions"]} tp={t["target_positions"]}')
