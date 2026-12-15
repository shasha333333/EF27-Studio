# 只读：重点看「发布/池/草稿」这些之前没查过的表，判断工坊发布到底登记了什么
import json
import os
import sqlite3

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
DB = os.path.join(ROOT, 'data', 'gateway', 'my-team.sqlite3')
OUT = os.path.join(os.path.dirname(__file__), '_data', 'exports', 'db-publish-tables.txt')

con = sqlite3.connect('file:%s?mode=ro' % DB.replace('\\', '/'), uri=True)
con.row_factory = sqlite3.Row
cur = con.cursor()
lines = []
w = lines.append

TABLES = ['growth_publications', 'growth_pools', 'growth_drafts', 'personal_ai_entries',
          'personal_ai_events', 'growth_wallet', 'growth_consumed', 'growth_promotions',
          'growth_nomination_tickets', 'meta', 'growth_state', 'agents', 'careerplan',
          'player_pool', 'agent_pool', 'squads', 'events', 'rentals', 'stepup']

w('# publish/pool tables')
for t in TABLES:
    cur.execute("select sql from sqlite_master where type='table' and name=?", (t,))
    r = cur.fetchone()
    if not r:
        w('\n## %s  (no such table)' % t)
        continue
    w('\n## %s\n%s' % (t, r[0]))
    try:
        cur.execute('select count(*) from %s' % t)
        n = cur.fetchone()[0]
    except sqlite3.Error as e:
        w('  count ERR %s' % e)
        continue
    w('  rows=%d' % n)
    if n == 0:
        continue
    try:
        cur.execute('select * from %s limit 3' % t)
        for row in cur.fetchall():
            d = {}
            for k in row.keys():
                v = row[k]
                if isinstance(v, (bytes, bytearray)):
                    v = '<bytes %d>' % len(v)
                elif isinstance(v, str) and len(v) > 300:
                    v = v[:300] + '...<len %d>' % len(v)
                d[k] = v
            w('  ROW ' + json.dumps(d, ensure_ascii=False, default=str))
    except sqlite3.Error as e:
        w('  sample ERR %s' % e)

# 80 张工坊卡是否都有 publication / pool 记录
cur.execute("select card_id from managed_cards where fingerprint like 'published-record:%'")
cards = [r[0] for r in cur.fetchall()]
w('\n## workshop cards: %d' % len(cards))

def has(table, col, val):
    try:
        cur.execute('select count(*) from %s where %s=?' % (table, col), (val,))
        return cur.fetchone()[0]
    except sqlite3.Error:
        return None

# growth_publications 里有没有以卡号/池为键的记录
cur.execute('select count(*) from growth_publications')
w('growth_publications rows=%d' % cur.fetchone()[0])
cur.execute('pragma table_info(growth_publications)')
cols = [r[1] for r in cur.fetchall()]
w('  cols: %s' % ', '.join(cols))

if 'card' in cols:
    hit = sum(1 for c in cards if has('growth_publications', 'card', c))
    w('  publications matching workshop cards: %d / %d' % (hit, len(cards)))
if 'pool' in cols:
    cur.execute('select distinct pool from growth_members where card in (%s)' % ','.join('?' * len(cards)), cards)
    pools = [r[0] for r in cur.fetchall()]
    w('  pools used by workshop cards: %d  sample=%s' % (len(pools), pools[:3]))
    hit = sum(1 for p in pools if has('growth_publications', 'pool', p))
    w('  publications matching those pools: %d / %d' % (hit, len(pools)))

# 池子定义在哪：growth_pools 是否覆盖这些 pool
if 'pool' in [r[1] for r in cur.execute('pragma table_info(growth_pools)')]:
    cur.execute('select count(*) from growth_pools')
    w('growth_pools rows=%d' % cur.fetchone()[0])
    hit = sum(1 for p in pools if has('growth_pools', 'pool', p))
    w('  growth_pools matching workshop pools: %d / %d' % (hit, len(pools)))

# personal_ai_entries 是否与卡相关
for t in ('personal_ai_entries', 'growth_drafts'):
    try:
        cur.execute('pragma table_info(%s)' % t)
        c = [r[1] for r in cur.fetchall()]
        w('%s cols: %s' % (t, ', '.join(c)))
    except sqlite3.Error as e:
        w('%s ERR %s' % (t, e))

# meta 键值（可能是发布版本信息）
w('\n## meta keys')
cur.execute('select * from meta')
for row in cur.fetchall():
    d = dict(row)
    s = json.dumps(d, ensure_ascii=False, default=str)
    w('  ' + (s[:260] + '...' if len(s) > 260 else s))

# growth_state 键
w('\n## growth_state')
cur.execute('select key, value from growth_state order by key')
for k, v in cur.fetchall():
    v = str(v)
    w('  %-40s %s' % (k, v[:120]))

os.makedirs(os.path.dirname(OUT), exist_ok=True)
with open(OUT, 'w', encoding='utf-8') as f:
    f.write('\n'.join(lines))
print('wrote %s (%d lines)' % (OUT, len(lines)))
for s in lines:
    if s.startswith('## ') or s.startswith('  rows=') or s.startswith('growth_publications rows') \
            or s.startswith('  publications') or s.startswith('  pools') or s.startswith('growth_pools rows') \
            or s.startswith('  growth_pools matching') or s.startswith('  cols:') or s.startswith('## workshop cards'):
        print(s)
