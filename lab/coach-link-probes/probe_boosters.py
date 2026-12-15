# -*- coding: utf-8 -*-
r"""Inspect CoachBooster.bin and the booster slots of every coach in the save."""
import json
import os
import sqlite3
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'runtime'))
import native_cpk as nc  # noqa: E402

with open(os.path.join(ROOT, 'game', 'cpk', 'dt870_console_win.cpk'), 'rb') as fh:
    cpk = nc.Cpk(fh.read())
data = nc.unwrap(cpk.read('common/etc/pesdb/CoachBooster.bin'))
print('CoachBooster rows', len(data) // 4)
attrs = {r['native_enum']: r['label'] for r in
         json.load(open(os.path.join(ROOT, 'studio', 'resources', 'native-coach-attributes.json'),
                        encoding='utf-8'))['rows']}
for i in range(0, len(data), 4):
    v = int.from_bytes(data[i:i + 4], 'little')
    bid = v & 0x3FF
    amount = (v >> 10) & 31
    attribute = (v >> 15) & 31
    print(f'  row {i//4:>2}: id={bid:<4} amount={amount:<3} attribute={attribute:<3} {attrs.get(attribute, "?")}')

p = os.path.join(ROOT, 'data', 'gateway', 'my-team.sqlite3').replace('\\', '/')
con = sqlite3.connect('file:' + p + '?immutable=1', uri=True)
rows = con.execute('SELECT coach_id, json FROM coaches ORDER BY coach_id').fetchall()
print('\ncoaches', len(rows))
maxv = 0
for cid, raw in rows:
    doc = json.loads(raw)
    ids = doc.get('ability_id') or []
    if len(ids) == 4:
        maxv = max(maxv, ids[0], ids[1])
        if ids[0] > 71 or ids[1] > 71:
            print(f'  {cid} {doc.get("name")}: {ids}')
print('max booster value', maxv)
