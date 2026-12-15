# -*- coding: utf-8 -*-
r"""Explain each payload bit as 'set iff positions intersect P_b'."""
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

rows = []
for i in range(0, len(data), 8):
    r = data[i:i + 8]
    lid = r[0] | ((r[1] & 3) << 8)
    if lid in templates:
        pos = {('s', p) for p in templates[lid]['source_positions']} | \
              {('t', p) for p in templates[lid]['target_positions']}
        rows.append((lid, pos, int.from_bytes(r[3:7], 'little')))

for b in range(32):
    on = [pos for _, pos, v in rows if (v >> b) & 1]
    off = [pos for _, pos, v in rows if not (v >> b) & 1]
    if not on:
        continue
    inter = set.intersection(*on)
    # candidate trigger set: positions that appear in every ON row
    # verify: rows containing any trigger must be ON
    if inter:
        bad = [pos for pos in off if pos & inter]
        print(f'bit {b:>2}: trigger={sorted(inter)} off-violations={len(bad)}')
    else:
        print(f'bit {b:>2}: no common position across ON rows ({len(on)} rows)')
