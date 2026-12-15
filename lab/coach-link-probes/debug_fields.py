# -*- coding: utf-8 -*-
r"""Debug CoachLink fields against templates row by row."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'runtime'))
import native_cpk as nc  # noqa: E402

TPL = json.load(open(os.path.join(ROOT, 'studio', 'pc-resources', 'native-coach-links.json'), encoding='utf-8'))
templates = {t['template_id']: t for t in TPL['templates']}
print('template ids:', sorted(templates))

with open(os.path.join(ROOT, 'game', 'cpk', 'dt200_console_all.cpk'), 'rb') as fh:
    data = nc.unwrap(nc.Cpk(fh.read()).read('common/etc/pesdb/CoachLink.bin'))
recs = [data[i:i + 8] for i in range(0, len(data), 8)]
by_id = {}
for r in recs:
    by_id.setdefault(r[0], r)

print(f'{"id":>4} {"b1>>2":>5} {"srcStyle":>8} {"b2&31":>5} {"tgtStyle":>8} {"b2>>4":>5} {"b3":>3} {"b4":>3} {"b5":>3} {"b6":>3}')
for tid in range(1, 33):
    r = by_id.get(tid)
    t = templates.get(tid)
    if not r or not t:
        print(tid, 'MISSING', bool(r), bool(t))
        continue
    print(f'{tid:>4} {r[1] >> 2:>5} {t["source_style"]:>8} {r[2] & 31:>5} {t["target_style"]:>8} '
          f'{r[2] >> 4:>5} {r[3]:>3} {r[4]:>3} {r[5]:>3} {r[6]:>3}')

print('\nextra rows:')
for r in recs[32:]:
    print(f'id={r[0]:>3}  {r.hex(" ")}')
