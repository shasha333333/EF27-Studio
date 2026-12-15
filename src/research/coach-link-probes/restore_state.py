# -*- coding: utf-8 -*-
r"""Restore Luis Enrique's coach row verbatim from a known-good backup,
and back up + drop the stale Download version.bin so the game rebuilds it."""
import os
import shutil
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SAVE = os.path.join(ROOT, 'data', 'gateway', 'my-team.sqlite3')
BAK_DB = os.path.join(ROOT, 'Trians', 'efb27-player-editor', 'experiments', 'backups',
                      'coach-tactics-9b5109757c1b4df7a94814b3b4b00b97.sqlite3')
if not os.path.isfile(BAK_DB):
    raise SystemExit('缺少旧备份：%s（V3 没有 Trians，不回退旧环境）' % BAK_DB)
VER = os.path.join(ROOT, 'game', 'ProgramData', 'KONAMI', 'eFootball', 'ST', 'Download', 'version.bin')
VER_BAK = os.path.join(ROOT, '_data', 'backups', 'version.bin.download-20261210.bak')

# 1) read original row
u = 'file:' + BAK_DB.replace('\\', '/') + '?immutable=1'
con = sqlite3.connect(u, uri=True)
row = con.execute('select json from coaches where coach_id=607162').fetchone()
con.close()
if not row:
    raise SystemExit('backup 里没有 607162')
orig = row[0]
print('original json len', len(orig))

# 2) write back verbatim
con = sqlite3.connect(SAVE)
cur = con.execute('select json from coaches where coach_id=607162').fetchone()[0]
if cur == orig:
    print('save row already identical')
else:
    con.execute('update coaches set json=? where coach_id=607162', (orig,))
    con.commit()
    print('save row restored')
    print('check:', con.execute('select json from coaches where coach_id=607162').fetchone()[0] == orig)
con.close()

# 3) version.bin backup + delete
if os.path.exists(VER):
    os.makedirs(os.path.dirname(VER_BAK), exist_ok=True)
    shutil.copy2(VER, VER_BAK)
    os.remove(VER)
    print('version.bin backed up to', VER_BAK, 'and removed')
else:
    print('version.bin already absent')
