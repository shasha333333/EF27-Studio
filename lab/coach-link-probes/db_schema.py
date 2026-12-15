# -*- coding: utf-8 -*-
r"""Inspect gateway sqlite DBs: schema, tables, and rows containing target ids (read-only)."""
import os
import sqlite3

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
TARGETS = [493, 924, 565, 817, 750, 953, 777, 944, 111, 720, 856]

for rel in (r'data\gateway\my-team.sqlite3', r'runtime\root\outputs\local-club.sqlite3'):
    db = os.path.join(ROOT, rel)
    print('#' * 70)
    print(db, os.path.getsize(db))
    con = sqlite3.connect(f'file:{db}?mode=ro', uri=True)
    cur = con.cursor()
    tabs = [r[0] for r in cur.execute(
        "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
    print('tables:', len(tabs))
    for t in tabs:
        cnt = cur.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
        cols = [r[1] for r in cur.execute(f'PRAGMA table_info("{t}")')]
        print(f'  {t:<40} rows={cnt:<8} cols={cols}')
