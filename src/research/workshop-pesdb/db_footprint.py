# 只读：导出存档里工坊卡的完整足迹（表结构 + 一张真工坊卡在四表里的行 + 相关状态表）
# 用法：.\python\python.exe -B work\ef27-workshop-pesdb\db_footprint.py [卡号]
import json
import os
import sqlite3
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
DB = os.path.join(ROOT, 'data', 'gateway', 'my-team.sqlite3')
OUT = os.path.join(os.path.dirname(__file__), '_data', 'exports', 'db-footprint.txt')
CARD = int(sys.argv[1]) if len(sys.argv) > 1 else 89055610058935  # Kane，真工坊卡

con = sqlite3.connect('file:%s?mode=ro' % DB.replace('\\', '/'), uri=True)
con.row_factory = sqlite3.Row
cur = con.cursor()

lines = []


def w(s=''):
    lines.append(s)


w('# DB footprint  card=%d' % CARD)
w('DB: %s  (%d bytes)' % (DB, os.path.getsize(DB)))

# 1) 全部对象
cur.execute("select type,name,sql from sqlite_master order by type,name")
objs = cur.fetchall()
w('\n## objects (%d)' % len(objs))
for t, n, sql in objs:
    w('  %-7s %s' % (t, n))

# 2) 相关表的建表语句
TABLES = ['managed_cards', 'growth_members', 'gameplayers', 'warehouse',
          'growth_receipts', 'growth_state', 'growth_trainings']
w('\n## schemas')
for t in TABLES:
    cur.execute("select sql from sqlite_master where type='table' and name=?", (t,))
    r = cur.fetchone()
    if r:
        w('\n### %s\n%s' % (t, r[0]))

# 3) 各表行数
w('\n## row counts')
for t, in [('managed_cards',), ('growth_members',), ('gameplayers',), ('warehouse',),
           ('growth_receipts',), ('growth_state',)]:
    try:
        cur.execute('select count(*) from %s' % t)
        w('  %-16s %d' % (t, cur.fetchone()[0]))
    except sqlite3.Error as e:
        w('  %-16s ERR %s' % (t, e))

# 4) 这张卡在每张表里的行
def dump(table, where, params):
    try:
        cur.execute('select * from %s where %s' % (table, where), params)
        rows = cur.fetchall()
    except sqlite3.Error as e:
        w('\n### %s  ERR %s' % (table, e))
        return
    w('\n### %s  rows=%d' % (table, len(rows)))
    for r in rows:
        d = dict(r)
        for k, v in list(d.items()):
            if isinstance(v, (bytes, bytearray)):
                d[k] = '<bytes %d>' % len(v)
            elif isinstance(v, str) and len(v) > 400:
                d[k] = v[:400] + '...<len %d>' % len(v)
        w(json.dumps(d, ensure_ascii=False, indent=2, default=str))

w('\n## card rows')
dump('managed_cards', "card_id=?", (CARD,))
dump('managed_cards', "card_id=?", (str(CARD),))
dump('growth_members', "card=?", (CARD,))
dump('growth_members', "card=?", (str(CARD),))
dump('gameplayers', "id=?", (CARD,))
dump('gameplayers', "id=?", (str(CARD),))
dump('warehouse', "id=?", (CARD,))
dump('warehouse', "id=?", (str(CARD),))

# 5) 一个真工坊卡实例的 payload 键（用于对比）
w('\n## sample payload keys')
cur.execute('select card_id, fingerprint, card_type, subtype, evidence, length(payload) from managed_cards '
            'where fingerprint like "published-record:%" limit 3')
for cid, fp, ct, st, ev, plen in cur.fetchall():
    cur.execute('select payload from managed_cards where card_id=?', (cid,))
    try:
        p = json.loads(cur.fetchone()[0])
        w('  card=%s fp=%s type=%s/%s ev=%s payloadKeys=%d' % (cid, fp, ct, st, ev, len(p)))
        w('    keys: %s' % ', '.join(sorted(p.keys())))
    except Exception as e:
        w('  card=%s payload parse fail %s' % (cid, e))

# 6) 现有卡号最大/最小（新卡号选址用）
cur.execute('select min(card_id), max(card_id) from managed_cards')
a, b = cur.fetchone()
w('\n## card_id range  %s .. %s' % (a, b))
cur.execute('select count(*) from managed_cards where fingerprint like "published-record:%"')
w('  published-record rows: %d' % cur.fetchone()[0])
cur.execute("select group_concat(name, ', ') from (select name from sqlite_master where type='table')")
w('  all tables: %s' % cur.fetchone()[0])

os.makedirs(os.path.dirname(OUT), exist_ok=True)
with open(OUT, 'w', encoding='utf-8') as f:
    f.write('\n'.join(lines))
print('wrote %s (%d lines)' % (OUT, len(lines)))
for s in lines:
    if s.startswith('## row counts') or s.startswith('  managed_cards') or s.startswith('  growth_members') \
            or s.startswith('  gameplayers') or s.startswith('  warehouse') or s.startswith('## card_id range') \
            or s.startswith('  published-record') or s.startswith('## objects'):
        print(s)
