# -*- coding: utf-8 -*-
r"""GF(2) solve, fixed: check bits 24..59 only and print per-position constants."""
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

N = 26
rows, outs = [], []
for t in range(1, 33):
    m = 0
    for p in templates[t]['source_positions']:
        m |= 1 << (p - 1)
    for p in templates[t]['target_positions']:
        m |= 1 << (12 + p - 1)
    m |= 1 << 24
    rows.append(m)
    outs.append(vals[t])


def solve(bit):
    aug = [((m), (v >> bit) & 1) for m, v in zip(rows, outs)]
    piv = {}
    for m, b in aug:
        while m:
            p = m.bit_length() - 1
            if p in piv:
                pm, pv = piv[p]
                m ^= pm
                b ^= pv
            else:
                piv[p] = (m, b)
                break
        else:
            if b:
                return None
    x = 0
    for p, (m, b) in reversed(sorted(piv.items())):
        rem = m & ~(1 << p)
        if (bin(rem & x).count('1') & 1) ^ b:
            x |= 1 << p
    return x


sol = {}
bad = []
for bit in range(24, 60):
    s = solve(bit)
    if s is None:
        bad.append(bit)
    else:
        sol[bit] = s
print('bad bits:', bad)
print('solved:', len(sol))

ok = True
for t in range(1, 33):
    m = 0
    for p in templates[t]['source_positions']:
        m |= 1 << (p - 1)
    for p in templates[t]['target_positions']:
        m |= 1 << (12 + p - 1)
    m |= 1 << 24
    v = 0
    for bit, s in sol.items():
        if bin(m & s).count('1') & 1:
            v |= 1 << bit
    if v != (vals[t] & (0xFFFFFFFF << 24)):
        ok = False
        print('mismatch', t, hex(v), hex(vals[t] & (0xFFFFFFFF << 24)))
print('verify bits24..59:', ok)

vars_ = [('sp%d' % p, p - 1) for p in range(1, 13)] + \
        [('tp%d' % p, 12 + p - 1) for p in range(1, 13)] + [('c', 24)]
for name, idx in vars_:
    v = 0
    for bit, s in sol.items():
        if (s >> idx) & 1:
            v |= 1 << bit
    if v:
        print(f'{name:>5}: {v:036b}  bits={[b for b in range(24,60) if v & (1<<b)]}')
