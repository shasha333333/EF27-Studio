# -*- coding: utf-8 -*-
r"""Brute-force fit CoachLink.bin 8-byte records against native-coach-links templates.

Fields to fit: source_style, target_style, effect.
Then report extra rows (id > 32) with decoded fields.
"""
import json
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'runtime'))
import native_cpk as nc  # noqa: E402

PC = os.path.join(ROOT, 'studio', 'pc-resources', 'native-coach-links.json')
TPL = json.load(open(PC, encoding='utf-8'))
templates = {t['template_id']: t for t in TPL['templates']}
print('template fields:', sorted(templates[1].keys()))
print('effect_by_template:', TPL.get('effect_by_template'))

with open(os.path.join(ROOT, 'game', 'cpk', 'dt200_console_all.cpk'), 'rb') as fh:
    cpk = nc.Cpk(fh.read())
data = nc.unwrap(cpk.read('common/etc/pesdb/CoachLink.bin'))
recs = [data[i:i + 8] for i in range(0, len(data), 8)]
print('bytes', len(data), 'records', len(recs))
ids = [r[0] for r in recs]
print('byte0 ids:', ids)
print('duplicates:', sorted({x for x in ids if ids.count(x) > 1}))

vals = [int.from_bytes(r, 'little') for r in recs]
rows = {r[0]: (i, vals[i]) for i, r in enumerate(recs)}


def fit(name, expect):
    """expect: dict id -> value. Find bit windows matching all."""
    ok = []
    for width in range(2, 9):
        mask = (1 << width) - 1
        for off in range(0, 57):
            good = True
            for tid, want in expect.items():
                if tid not in rows:
                    good = False
                    break
                got = (rows[tid][1] >> off) & mask
                if got != want:
                    good = False
                    break
            if good:
                ok.append((off, width))
    print(f'{name}: windows {ok}')

for field in ('source_style', 'target_style', 'effect'):
    expect = {tid: t[field] for tid, t in templates.items()}
    fit(field, expect)

# positions: try mask over 12 bits for each list (bit i = position i+1)
def posmask(ps):
    m = 0
    for p in ps:
        m |= 1 << (p - 1)
    return m

for field in ('source_positions', 'target_positions'):
    expect = {tid: posmask(t[field]) for tid, t in templates.items()}
    fit(field, expect)
