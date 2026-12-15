# -*- coding: utf-8 -*-
r"""Model-free search: bit windows whose value is a consistent code for the
position set (equal codes <=> equal position sets) over the 32 templates."""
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


def consistent(field, off, width):
    sets, codes = {}, {}
    mask = (1 << width) - 1
    for t in range(1, 33):
        pset = tuple(sorted(templates[t][field]))
        code = (vals[t] >> off) & mask
        if pset in sets and sets[pset] != code:
            return False
        if code in codes and codes[code] != pset:
            return False
        sets[pset] = code
        codes[code] = pset
    return len(set(sets.values())) >= 6


for field in ('source_positions', 'target_positions'):
    found = []
    for width in range(3, 13):
        for off in range(0, 65 - width):
            if consistent(field, off, width):
                found.append((off, width))
    print(field, 'candidates:', found)
    for off, width in found[:12]:
        mask = (1 << width) - 1
        m = {}
        for t in range(1, 33):
            m.setdefault(tuple(sorted(templates[t][field])), (vals[t] >> off) & mask)
        print('  off', off, 'w', width, dict(sorted(m.items())))
