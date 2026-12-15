# -*- coding: utf-8 -*-
r"""Derive per-position bits: value = OR of one source bit + one target bit per position."""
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

exact = {}
for bit in range(21, 56):
    src = [p for p in range(1, 13)
           if all(bool((vals[t] >> bit) & 1) == (p in templates[t]['source_positions']) for t in base)]
    tgt = [p for p in range(1, 13)
           if all(bool((vals[t] >> bit) & 1) == (p in templates[t]['target_positions']) for t in base)]
    if src or tgt:
        exact[bit] = (src, tgt)
for bit, (src, tgt) in sorted(exact.items()):
    print(f'bit {bit:>2}  source={src}  target={tgt}')

# verify OR model with assignment: choose first candidate
sb, tb = {}, {}
for bit, (src, tgt) in exact.items():
    for p in src:
        sb.setdefault(p, set()).add(bit)
    for p in tgt:
        tb.setdefault(p, set()).add(bit)
print('\nper-position bits:')
for p in range(1, 13):
    print(f'  p{p:>2} source={sorted(sb.get(p, []))} target={sorted(tb.get(p, []))}')


def decode(val):
    src, tgt = [], []
    for p in range(1, 13):
        if any((val >> b) & 1 for b in sb.get(p, [])):
            src.append(p)
        if any((val >> b) & 1 for b in tb.get(p, [])):
            tgt.append(p)
    return src, tgt


print('\nverify:')
bad = 0
for t in base:
    s, g = decode(vals[t])
    if s != templates[t]['source_positions'] or g != templates[t]['target_positions']:
        bad += 1
        print(' mismatch', t, s, g, templates[t]['source_positions'], templates[t]['target_positions'])
print('bad =', bad)

print('\nall 49 rows decoded:')
for lid in sorted(recs):
    v = int.from_bytes(recs[lid], 'little')
    s, g = decode(v)
    print(f'{lid:>4}  src={s} tgt={g}')
