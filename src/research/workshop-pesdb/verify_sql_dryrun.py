# 在存档副本上试跑生成的 SQL，不改真存档
import os
import shutil
import sqlite3
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
DB = os.path.join(ROOT, 'data', 'gateway', 'my-team.sqlite3')
SQL = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
    os.path.dirname(__file__), '_data', 'exports', 'emit-card-90155121687423.sql')
TMP = os.path.join(os.path.dirname(__file__), '_data', 'exports', '_dryrun.sqlite3')

os.makedirs(os.path.dirname(TMP), exist_ok=True)
shutil.copyfile(DB, TMP)
sql = open(SQL, encoding='utf-8').read()
con = sqlite3.connect(TMP)
cur = con.cursor()
before = {t: cur.execute('select count(*) from %s' % t).fetchone()[0]
          for t in ('managed_cards', 'growth_members', 'gameplayers', 'warehouse')}
try:
    cur.executescript(sql)
    con.commit()
except sqlite3.Error as e:
    print('SQL FAIL:', e)
    con.close()
    os.remove(TMP)
    sys.exit(1)
after = {t: cur.execute('select count(*) from %s' % t).fetchone()[0]
         for t in ('managed_cards', 'growth_members', 'gameplayers', 'warehouse')}
print('before', before)
print('after ', after)
print('serial state:', cur.execute("select value from growth_state where key='serial'").fetchone()[0])
row = cur.execute("select job.cid from (select card_id as cid from managed_cards where fingerprint like 'published-record:90155121687423') job").fetchone()
print('new card present:', bool(row))
print('gm row:', cur.execute('select pool from growth_members where card=?', ('90155121687423',)).fetchone())
print('gp row:', cur.execute('select serial, source from gameplayers where id=?', ('90155121687423',)).fetchone())
con.close()
os.remove(TMP)
print('dryrun OK, temp removed')
