# -*- coding: utf-8 -*-
r"""Search for group-code fields for source/target positions."""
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

GROUP = {1: 1, 2: 2, 3: 2, 4: 3, 5: 4, 6: 5, 7: 5, 8: 6, 9: 7, 10: 7, 11: 8, 12: 9}


def g(pos):
    return GROUP[pos]


fields = {
    'sp1g': lambda t: g(t['source_positions'][0]),
    'sp2g': lambda t: g(t['source_positions'][1]) if len(t['source_positions']) > 1 else 0,
    'tp1g': lambda t: g(t['target_positions'][0]),
    'tp2g': lambda t: g(t['target_positions'][1]) if len(t['target_positions']) > 1 else 0,
    'spcnt': lambda t: len(t['source_positions']),
    'tpcnt': lambda t: len(t['target_positions']),
}
for name, fn in fields.items():
    want = {t: fn(templates[t]) for t in range(1, 33)}
    hits = []
    for width in range(1, 9):
        mask = (1 << width) - 1
        for off in range(0, 65 - width):
            if all(((vals[t] >> off) & mask) == want[t] for t in want):
                hits.append((off, width))
    print(f'{name}: {hits}')

# print b3..b6 as 32-bit window in binary for eyeballing
print()
for t in range(1, 33):
    v = vals[t] >> 21
    print(f'{t:>3} {v & ((1 << 35) - 1):035b}  sp={templates[t]["source_positions"]} tp={templates[t]["target_positions"]}')
