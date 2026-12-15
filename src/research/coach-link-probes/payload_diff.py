# -*- coding: utf-8 -*-
r"""Additive analysis: payload differences for position-set neighbours."""
import json
import os
import itertools
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'runtime'))
import native_cpk as nc  # noqa: E402

TPL = json.load(open(os.path.join(ROOT, 'studio', 'pc-resources', 'native-coach-links.json'), encoding='utf-8'))
templates = {t['template_id']: t for t in TPL['templates']}
with open(os.path.join(ROOT, 'game', 'cpk', 'dt200_console_all.cpk'), 'rb') as fh:
    data = nc.unwrap(nc.Cpk(fh.read()).read('common/etc/pesdb/CoachLink.bin'))
rows = []
for i in range(0, len(data), 8):
    r = data[i:i + 8]
    lid = r[0] | ((r[1] & 3) << 8)
    rows.append((lid, r, int.from_bytes(r[3:7], 'little')))

base = [(lid, r, p) for lid, r, p in rows if lid <= 32]
print('distinct payloads:', len({p for _, _, p in base}))
for lid, r, p in base:
    t = templates[lid]
    print(f'{lid:>3} payload={p:#010x} sp={t["source_positions"]} tp={t["target_positions"]}')

print('\nneighbour pairs (one position differs):')
cands = {}
for (l1, r1, p1), (l2, r2, p2) in itertools.combinations(base, 2):
    t1, t2 = templates[l1], templates[l2]
    dsp = set(t2['source_positions']) ^ set(t1['source_positions'])
    dtp = set(t2['target_positions']) ^ set(t1['target_positions'])
    if len(dsp) + len(dtp) == 1:
        key = ('sp', next(iter(dsp))) if dsp else ('tp', next(iter(dtp)))
        diff = p2 - p1
        cands.setdefault(key, set()).add((l1, l2, diff))
for k, v in sorted(cands.items()):
    print(k, sorted(v)[:6])
