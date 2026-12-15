# -*- coding: utf-8 -*-
r"""Dump full coach rows from my-team.sqlite3 for target coach ids (read-only)."""
import json
import os
import sqlite3

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
DB = os.path.join(ROOT, 'data', 'gateway', 'my-team.sqlite3')

TARGETS = [607162, 736020, 933736, 989711]
# also names
NAMES = ['Luis Enrique', 'Benitez', 'Ancelotti', 'Ferguson', '恩里克', '贝尼特斯', '安切洛蒂', '弗格森']

con = sqlite3.connect(f'file:{DB}?mode=ro', uri=True)
cur = con.cursor()
cols = [r[1] for r in cur.execute('PRAGMA table_info(coaches)')]
print('coaches columns:', cols)
rows = cur.execute('SELECT coach_id, serial, json FROM coaches').fetchall()
print('total rows:', len(rows))
for cid, serial, raw in rows:
    doc = json.loads(raw)
    name = doc.get('name') or ''
    hit = cid in TARGETS or any(n.lower() in json.dumps(doc, ensure_ascii=False).lower() for n in ('ancelotti', 'benitez', 'ferguson', 'luis enrique'))
    if hit:
        print('=' * 70)
        print('coach_id', cid, 'serial', serial)
        print(json.dumps(doc, ensure_ascii=False, indent=1)[:4000])
