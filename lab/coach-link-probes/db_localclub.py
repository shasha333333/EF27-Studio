# -*- coding: utf-8 -*-
r"""Inspect local-club.sqlite3 schema and coach/link related tables (read-only)."""
import os
import sqlite3

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
db = os.path.join(ROOT, r'runtime\root\outputs\efootball\local-club.sqlite3')
print(db, os.path.getsize(db))
con = sqlite3.connect(f'file:{db}?mode=ro', uri=True)
cur = con.cursor()
tabs = [r[0] for r in cur.execute(
    "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
print('tables:', len(tabs))
for t in tabs:
    cnt = cur.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
    cols = [r[1] for r in cur.execute(f'PRAGMA table_info("{t}")')]
    flag = ' <== coach/link' if ('coach' in t.lower() or 'link' in t.lower()) else ''
    print(f'  {t:<44} rows={cnt:<8} cols={cols}{flag}')
