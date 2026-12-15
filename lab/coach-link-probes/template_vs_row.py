# -*- coding: utf-8 -*-
r"""Print template vs CoachLink record fields incl. native styles."""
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
recs = [data[i:i + 8] for i in range(0, len(data), 8)]
print('runtime of t1:', templates[1]['runtime'], ' row1:', recs[0].hex(' '))

for tid in range(1, 33):
    t = templates[tid]
    r = recs[tid - 1]
    print(f'{tid:>3} src={t["source_style"]:>3}/{t["source_native_style"]:>3} '
          f'tgt={t["target_style"]:>3}/{t["target_native_style"]:>3} '
          f'sp={",".join(map(str, t["source_positions"])):<6} tp={",".join(map(str, t["target_positions"])):<6} '
          f'cond={t.get("condition_mode")} | b3={r[3]:>3} b4={r[4]:>3} b5={r[5]:>3} b6={r[6]:>3}')
