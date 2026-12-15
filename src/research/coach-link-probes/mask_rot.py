# -*- coding: utf-8 -*-
r"""Search 12/13-bit masks with cyclic rotations/reflections over cpk records."""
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

for field in ('source_positions', 'target_positions'):
    found = []
    for off in range(0, 53):
        for base in (0, 1):  # 0-based or 1-based
            for k in range(13):
                ok = True
                for t in range(1, 33):
                    want = 0
                    for p in templates[t][field]:
                        want |= 1 << ((p - base + k) % 13)
                    got = (vals[t] >> (off + 0)) & ((1 << 13) - 1)
                    if got != want:
                        ok = False
                        break
                if ok:
                    found.append((off, base, k, 'fwd'))
            for k in range(13):
                ok = True
                for t in range(1, 33):
                    want = 0
                    for p in templates[t][field]:
                        want |= 1 << ((12 - (p - base) + k) % 13)
                    got = (vals[t] >> off) & ((1 << 13) - 1)
                    if got != want:
                        ok = False
                        break
                if ok:
                    found.append((off, base, k, 'rev'))
    print(field, found)
