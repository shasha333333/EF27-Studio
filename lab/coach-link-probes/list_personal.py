# -*- coding: utf-8 -*-
r"""List the 10 personal coaches with names and link slots."""
import json
import os
import sqlite3

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
DB = os.path.join(ROOT, 'data', 'gateway', 'my-team.sqlite3')
ident = json.load(open(os.path.join(ROOT, 'data', 'studio', 'pc-native', 'team-identities.json'), encoding='utf-8'))

con = sqlite3.connect(f'file:{DB}?mode=ro', uri=True)
rows = {cid: json.loads(raw) for cid, raw in con.execute('SELECT coach_id, json FROM coaches')}

uuid2coach = ident['coaches']
links = ident['links']
by_coach = {}
for key, lid in links.items():
    u, slot = key.rsplit(':', 1)
    cid = uuid2coach.get(u)
    by_coach.setdefault(cid, {})[slot] = lid

out = []
for cid in sorted(by_coach):
    doc = rows.get(cid, {})
    out.append((cid, doc.get('name'), doc.get('type'), doc.get('ability_id'), by_coach[cid]))
for cid, name, typ, ab, lk in out:
    print(f'{cid:>8}  {str(name):<24} {typ:<8} ability={ab} links={lk}')
