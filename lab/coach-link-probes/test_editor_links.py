# -*- coding: utf-8 -*-
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
TRIANS = ROOT / 'Trians' / 'efb27-player-editor'
if not (TRIANS / 'editor.py').is_file():
    raise SystemExit('缺少 %s（V3 没有 Trians 目录，不回退旧环境）' % TRIANS)
sys.path.insert(0, str(TRIANS))

import editor  # noqa: E402

print('GAME =', editor.GAME)
cat = editor.coach_link_catalog()
print('links =', len(cat))
print('493 ->', editor.coach_link_text(493))
print('565 ->', editor.coach_link_text(565))
print('445 ->', editor.coach_link_text(445))
print('first choices:', editor.coach_link_choices()[:2])

import sqlite3
from contextlib import closing
with closing(editor.database(editor.SOURCE)) as conn:
    rows = conn.execute('SELECT coach_id, serial, json FROM coaches ORDER BY serial').fetchall()
print('coaches', len(rows))
for cid, serial, raw in rows:
    import json
    doc = json.loads(raw)
    if cid in (607162, 933736, 736020, 989711):
        print(cid, doc.get('name'), doc.get('ability_id'))
