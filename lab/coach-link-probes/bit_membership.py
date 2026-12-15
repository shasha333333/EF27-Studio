# -*- coding: utf-8 -*-
r"""Find, for each position code 1..12, single record bits that mark membership."""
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

for side in ('source_positions', 'target_positions'):
    print(f'== {side}')
    for p in range(1, 13):
        want = [p in templates[t][side] for t in range(1, 33)]
        if not any(want):
            continue
        hits = []
        for bit in range(64):
            got = [bool((vals[t] >> bit) & 1) for t in range(1, 33)]
            if got == want:
                hits.append(bit)
        print(f'  pos {p:>2}: bits {hits}')

# combined: maybe mask bits for all positions occupy 12 bits in some order;
# check whether the 12-bit window at offset o equals mask with a permutation
print('\nwindow check (12 bits, any offset, compare membership vector per bit order)')
for off in range(0, 53):
    ok = True
    for p in range(1, 13):
        want = [p in templates[t]['source_positions'] for t in range(1, 33)]
        got = [bool((vals[t] >> (off + p - 1)) & 1) for t in range(1, 33)]
        if got != want:
            ok = False
            break
    if ok:
        print('  source match at', off)
