# 只读：看存档最近有没有新增卡（谁在哪张表新增了一行）
import os
import sqlite3

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
DB = os.path.join(ROOT, 'data', 'gateway', 'my-team.sqlite3')
con = sqlite3.connect('file:%s?mode=ro' % DB.replace('\\', '/'), uri=True)
cur = con.cursor()

print('counts:', {t: cur.execute('select count(*) from %s' % t).fetchone()[0]
                  for t in ('managed_cards', 'growth_members', 'gameplayers', 'warehouse')})
print()
print('-- gameplayers 最新 serial')
for r in cur.execute('select id, serial, source, acquired_at from gameplayers order by serial desc limit 6'):
    print('  ', r)
print()
print('-- managed_cards 最新插入（rowid 倒序）')
for r in cur.execute('select rowid, card_id, fingerprint, card_type, evidence from managed_cards order by rowid desc limit 5'):
    print('  ', r)
print()
print('-- growth_members 最新（rowid 倒序）')
for r in cur.execute('select rowid, pool, card from growth_members order by rowid desc limit 5'):
    print('  ', r)
print()
print('-- events 最新 8 条')
for r in cur.execute('select id, at, kind, substr(detail,1,120) from events order by id desc limit 8'):
    print('  ', r)
print()
print('-- growth_receipts 最新 3 条 scope/request_id')
for r in cur.execute('select scope, request_id, substr(response,1,100) from growth_receipts order by rowid desc limit 3'):
    print('  ', r)
