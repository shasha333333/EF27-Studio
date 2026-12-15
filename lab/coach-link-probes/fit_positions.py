# -*- coding: utf-8 -*-
r"""Find position encoding: brute force 12-bit masks and packed 4-bit pairs."""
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
    lid = r[0] | ((r[1] & 3) << 8)
    vals[lid] = int.from_bytes(r, 'little')

print('json ids:', sorted(vals)[:5], '...', sorted(vals)[-5:])


def search(name, enc, width):
    hits = []
    for off in range(0, 65 - width):
        mask = (1 << width) - 1
        if all(((vals[tid] >> off) & mask) == enc(templates[tid]) for tid in range(1, 33)):
            hits.append(off)
    print(f'{name}: offsets {hits}')


def mask1b(t):
    m = 0
    for p in t:
        m |= 1 << (p - 1)
    return m


def mask0b(t):
    m = 0
    for p in t:
        m |= 1 << p
    return m


def pair4(t):
    ps = sorted(t)
    a = ps[0] - 1
    b = (ps[1] - 1) if len(ps) > 1 else 0
    return a | (b << 4)


def pair4b(t):
    ps = sorted(t, reverse=True)
    a = ps[0] - 1
    b = (ps[1] - 1) if len(ps) > 1 else 0
    return a | (b << 4)


for nm, fn, w in (('src mask1', lambda t: mask1b(t['source_positions']), 12),
                  ('tgt mask1', lambda t: mask1b(t['target_positions']), 12),
                  ('src mask0', lambda t: mask0b(t['source_positions']), 13),
                  ('tgt mask0', lambda t: mask0b(t['target_positions']), 13),
                  ('src pair4', lambda t: pair4(t['source_positions']), 8),
                  ('tgt pair4', lambda t: pair4(t['target_positions']), 8),
                  ('src pair4b', lambda t: pair4b(t['source_positions']), 8),
                  ('tgt pair4b', lambda t: pair4b(t['target_positions']), 8)):
    search(nm, fn, w)

# show raw bits per record for rows 1..32
for tid in range(1, 33):
    v = vals[tid]
    print(f'{tid:>3} id={tid:>4} bits={v:064b} src={templates[tid]["source_positions"]} tgt={templates[tid]["target_positions"]}')
