# -*- coding: utf-8 -*-
r"""Solve positions as a GF(2) linear code: value bits = XOR of per-position constants."""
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

NVAR = 26  # bit p of source (1..12) and target (13..24), plus constant term
rows = []
outs = []
for t in range(1, 33):
    mask = 0
    for p in templates[t]['source_positions']:
        mask |= 1 << (p - 1)
    for p in templates[t]['target_positions']:
        mask |= 1 << (12 + p - 1)
    mask |= 1 << 24  # constant
    rows.append(mask)
    outs.append(vals[t])

# Gaussian elimination over GF(2) for each output bit, solving A x = b
# x is 26 bits: constants for each var.
def solve(bit):
    # augmented rows
    aug = []
    for mask, v in zip(rows, outs):
        aug.append((mask, (v >> bit) & 1))
    piv = {}
    for mask, b in aug:
        m, val = mask, b
        while m:
            p = m.bit_length() - 1
            if p in piv:
                pm, pv = piv[p]
                m ^= pm
                val ^= pv
            else:
                piv[p] = (m, val)
                break
        else:
            if val:
                return None  # inconsistent
    # back substitution to get a particular solution (free vars = 0)
    sol = 0
    for p in sorted(piv, reverse=False):
        m, val = piv[p]
        # m has highest bit p; other bits are free/lower pivots
        if bin(m).count('1') == 1:
            if val:
                sol |= 1 << p
        # general handling below (solve from high to low)
    # proper: iterate from lowest pivot to highest
    piv_list = sorted(piv.items())
    x = 0
    for p, (m, val) in reversed(piv_list):
        rem = m & ~(1 << p)
        parity = bin(rem & x).count('1') & 1
        if parity ^ val:
            x |= 1 << p
    return x


sols = []
bad = []
for bit in range(24, 60):
    s = solve(bit)
    if s is None:
        bad.append(bit)
    else:
        sols.append((bit, s))
print('inconsistent bits:', bad)
print('solved bits:', len(sols))
# verify
ok = True
for t in range(1, 33):
    mask = 0
    for p in templates[t]['source_positions']:
        mask |= 1 << (p - 1)
    for p in templates[t]['target_positions']:
        mask |= 1 << (12 + p - 1)
    mask |= 1 << 24
    v = 0
    for bit, s in sols:
        if bin(mask & s).count('1') & 1:
            v |= 1 << bit
    if v != vals[t]:
        ok = False
        print('mismatch', t, hex(v), hex(vals[t]))
print('verify:', ok)

# print per-position constants for bits 21..55
for name, idx in [('sp%d' % p, p - 1) for p in range(1, 13)] + \
                 [('tp%d' % p, 12 + p - 1) for p in range(1, 13)] + [('const', 24)]:
    v = 0
    for bit, s in sols:
        if (s >> idx) & 1:
            v |= 1 << bit
    print(f'{name:>6}: {v:035b}')
