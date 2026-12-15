# -*- coding: utf-8 -*-
r"""Try to reproduce _personal_coach_revision from the stored JSON."""
import hashlib
import json
import os
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
p = os.path.join(ROOT, 'Trians', 'efb27-player-editor', 'experiments', 'backups',
                 'coach-tactics-9b5109757c1b4df7a94814b3b4b00b97.sqlite3')
if not os.path.isfile(p):
    raise SystemExit('缺少旧备份：%s（V3 没有 Trians，不回退旧环境）' % p)
u = 'file:' + p.replace('\\', '/') + '?immutable=1'
con = sqlite3.connect(u, uri=True)
raw = con.execute('select json from coaches where coach_id=607162').fetchone()[0]
doc = json.loads(raw)
rev = doc['_personal_coach_revision']
print('rev', rev)
print('raw', raw)

variants = {}
# 1. compact json without revision
d2 = {k: v for k, v in doc.items() if k != '_personal_coach_revision'}
variants['compact_no_rev'] = json.dumps(d2, ensure_ascii=False, separators=(',', ':'))
variants['default_no_rev'] = json.dumps(d2, ensure_ascii=False)
# 2. compact json with revision field removed but sorted keys
variants['sorted_no_rev'] = json.dumps(d2, ensure_ascii=False, separators=(',', ':'), sort_keys=True)
# 3. raw with revision value blanked
variants['raw_blank_rev'] = raw.replace(rev, '')
variants['raw_sorted'] = raw

for name, s in variants.items():
    h = hashlib.sha256(s.encode('utf-8')).hexdigest()
    print(f'{name:16} {h}  match={h == rev}')

# maybe revision is sha256 of ability_id + uuid?
for s in (json.dumps(doc['ability_id']), json.dumps(doc['ability_id'], separators=(',', ':')),
          doc['_personal_coach_uuid']):
    h = hashlib.sha256(s.encode()).hexdigest()
    print('cand', s[:40], h[:16], h == rev)
