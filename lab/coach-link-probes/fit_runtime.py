# -*- coding: utf-8 -*-
r"""Fit positions on the native 'runtime' 8-byte values instead of cpk rows."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
TPL = json.load(open(os.path.join(ROOT, 'studio', 'pc-resources', 'native-coach-links.json'), encoding='utf-8'))
templates = {t['template_id']: t for t in TPL['templates']}
vals = {t: int.from_bytes(bytes.fromhex(templates[t]['runtime']), 'little') for t in templates}
for t in (1, 8, 17, 27):
    print(t, templates[t]['runtime'], hex(vals[t]), f'{vals[t]:064b}')


def search(name, fn, widths=(4, 5, 6, 8, 12, 13)):
    want = {t: fn(templates[t]) for t in vals}
    for width in widths:
        mask = (1 << width) - 1
        for off in range(0, 65 - width):
            if all(((vals[t] >> off) & mask) == want[t] for t in want):
                print(f'  {name}: off={off} w={width}')


def mask1(t):
    m = 0
    for p in t:
        m |= 1 << (p - 1)
    return m


def mask0(t):
    m = 0
    for p in t:
        m |= 1 << p
    return m


for nm, fn in (('src mask1', lambda t: mask1(t['source_positions'])),
               ('tgt mask1', lambda t: mask1(t['target_positions'])),
               ('src mask0', lambda t: mask0(t['source_positions'])),
               ('tgt mask0', lambda t: mask0(t['target_positions'])),
               ('src cnt', lambda t: len(t['source_positions'])),
               ('tgt cnt', lambda t: len(t['target_positions']))):
    search(nm, fn)

for t in range(1, 33):
    v = vals[t]
    print(f'{t:>3} {v:064b} sp={templates[t]["source_positions"]} tp={templates[t]["target_positions"]}')
