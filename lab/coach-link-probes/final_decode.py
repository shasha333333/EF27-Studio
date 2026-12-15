# -*- coding: utf-8 -*-
r"""Final position decoder for CoachLink.bin (bits 21..55).

Model: each position p on a side contributes exactly one bit (some positions share
a single bit when they always co-occur in the reference data).  Decode = OR of the
bits of the positions present.
"""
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
recs = {}
for i in range(0, len(data), 8):
    r = data[i:i + 8]
    recs[r[0] | ((r[1] & 3) << 8)] = r

base = {lid: recs[lid] for lid in range(1, 33)}
vals = {lid: int.from_bytes(r, 'little') for lid, r in base.items()}

src_map, tgt_map = {}, {}
for bit in range(21, 56):
    src = [p for p in range(1, 13)
           if any(p in templates[t]['source_positions'] for t in base)
           and all(bool((vals[t] >> bit) & 1) == (p in templates[t]['source_positions']) for t in base)]
    tgt = [p for p in range(1, 13)
           if any(p in templates[t]['target_positions'] for t in base)
           and all(bool((vals[t] >> bit) & 1) == (p in templates[t]['target_positions']) for t in base)]
    if src:
        src_map[bit] = src
    if tgt:
        tgt_map[bit] = tgt

print('source bits:', {b: v for b, v in sorted(src_map.items())})
print('target bits:', {b: v for b, v in sorted(tgt_map.items())})
known = set(src_map) | set(tgt_map)


def decode(val):
    s, g, unknown = set(), set(), []
    for bit in range(21, 56):
        if not (val >> bit) & 1:
            continue
        if bit in src_map:
            s.update(src_map[bit])
        elif bit in tgt_map:
            g.update(tgt_map[bit])
        else:
            unknown.append(bit)
    return sorted(s), sorted(g), unknown


bad = 0
for t in base:
    s, g, unk = decode(vals[t])
    if s != sorted(templates[t]['source_positions']) or g != sorted(templates[t]['target_positions']):
        bad += 1
        print('mismatch', t, s, g, templates[t]['source_positions'], templates[t]['target_positions'], 'unk', unk)
print('verify bad =', bad)

print('\nlink_id  src   tgt   unknown_bits')
for lid in sorted(recs):
    v = int.from_bytes(recs[lid], 'little')
    s, g, unk = decode(v)
    print(f'{lid:>7}  {s!s:<10} {g!s:<10} {unk}')
