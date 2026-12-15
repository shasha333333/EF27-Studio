# 只读：打印工坊发布登记的 state 键值
import os
import sqlite3

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
DB = os.path.join(ROOT, 'data', 'gateway', 'my-team.sqlite3')
con = sqlite3.connect('file:%s?mode=ro' % DB.replace('\\', '/'), uri=True)
cur = con.cursor()

KEYS = ['growth-v3-workshop-release', 'growth-content-reset-id', 'growth-content-reset-release',
        'protected-player-delivery', 'growth-pack-pools-release', 'catalogue_revision',
        'serial', 'resource_revision', 'growth-cleared-players']
for k in KEYS:
    r = cur.execute('select value from growth_state where key=?', (k,)).fetchone()
    print('===', k)
    print(r[0] if r else '(missing)')

print('=== growth-pack-pools')
v = cur.execute("select value from growth_state where key='growth-pack-pools'").fetchone()
print(v[0][:700] if v else '(missing)')

print('=== pool-settings:pack-fad5ca8d')
r = cur.execute("select value from growth_state where key='pool-settings:pack-fad5ca8d-abce-47fe-84bf-d58ac9e2ef6b'").fetchone()
print(r[0] if r else '(missing)')
