# 生成「工坊卡在存档侧」的完整 SQL（只读模板行 → 打印 SQL；默认不写盘，--apply 才执行）
# 用法：
#   .\python\python.exe -B work\ef27-workshop-pesdb\emit_sql.py                      # 打印 SQL
#   .\python\python.exe -B work\ef27-workshop-pesdb\emit_sql.py --new-id 90155121687423 --name "Test Tester"
#   .\python\python.exe -B work\ef27-workshop-pesdb\emit_sql.py --apply --new-id ...  # 真写（先备份！）
#
# 结论提醒：这份 SQL 只能让卡「进列表 + 被工具读」，游戏里仍会空白/默认值——
# 显示数据在 releases\<hash>\players.json（加密，只允许官方进程解密）+ cpk 主数据表（dt870 有哈希校验）。
# 详见 work\ef27-workshop-pesdb\发布足迹与数据库指令.md
import argparse
import json
import os
import sqlite3
import sys
import uuid

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
DB = os.path.join(ROOT, 'data', 'gateway', 'my-team.sqlite3')
DEFAULT_TPL = '89055610058935'  # Kane，真工坊卡


def q(s):
    return "'" + str(s).replace("'", "''") + "'"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--new-id', type=int, default=90155121687423)
    ap.add_argument('--template', default=DEFAULT_TPL)
    ap.add_argument('--name', default='Test Tester')
    ap.add_argument('--uuid', default=None, help='_personal_player_uuid，默认随机')
    ap.add_argument('--pool', default=None, help='池，默认沿用模板卡所在池')
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--out', default=None)
    a = ap.parse_args()

    con = sqlite3.connect(('file:%s?mode=ro' % DB.replace('\\', '/')) if not a.apply else DB, uri=not a.apply)
    con.row_factory = sqlite3.Row
    cur = con.cursor()

    tpl = a.template
    row = cur.execute('select * from managed_cards where card_id=?', (tpl,)).fetchone()
    if not row:
        sys.exit('模板卡不在 managed_cards: %s' % tpl)
    gmrow = cur.execute('select * from growth_members where card=?', (tpl,)).fetchone()
    gprob = cur.execute('select * from gameplayers where id=? order by serial limit 1', (tpl,)).fetchone()

    tpl_payload = json.loads(row['payload'])
    new_uuid = a.uuid or str(uuid.uuid4())
    pool = a.pool or (gmrow['pool'] if gmrow else 'pack-fad5ca8d-abce-47fe-84bf-d58ac9e2ef6b')
    next_serial = int(cur.execute("select value from growth_state where key='serial'").fetchone()[0]) + 1
    new_id = a.new_id

    # managed_cards.payload
    mc = dict(tpl_payload)
    mc['name'] = mc['name_en'] = mc['player_name'] = a.name
    mc['_personal_player_uuid'] = new_uuid
    mc['gameplayer_id'] = {'id': new_id, 'serial': tpl_payload.get('gameplayer_id', {}).get('serial', 1)}

    # growth_members.payload（池成员：serial 必须是 0）
    gm = dict(mc)
    gm['gameplayer_id'] = {'id': new_id, 'serial': 0}

    # gameplayers.json（实例：真实 serial）
    gp = json.loads(gprob['json']) if gprob else dict(mc)
    gp['name'] = gp['name_en'] = gp['player_name'] = a.name
    gp['_personal_player_uuid'] = new_uuid
    gp['gameplayer_id'] = {'id': new_id, 'serial': next_serial}

    ps = json.loads(cur.execute("select value from growth_state where key=?",
                                ('pool-settings:' + pool,)).fetchone()[0]) \
        if cur.execute("select 1 from growth_state where key=?", ('pool-settings:' + pool,)).fetchone() else None
    if ps is not None:
        ps.setdefault('weights', {})[str(new_id)] = 1

    L = []
    w = L.append
    w('-- 工坊卡存档侧完整足迹（emit_sql.py 生成，模板 %s → 新卡 %d）' % (tpl, new_id))
    w('-- 只覆盖 DB 层；游戏内显示还需要 releases 的加密 players.json 与 cpk 表，见配套 md')
    w('-- 备份: Copy-Item data\\gateway\\my-team.sqlite3 <备份>  （先退游戏与网关 8086）')
    w('PRAGMA foreign_keys=OFF;')
    w('BEGIN IMMEDIATE;')
    w('')
    w('-- ① 卡定义（加卡器只读这张表）')
    w('INSERT OR REPLACE INTO managed_cards(card_id,fingerprint,payload,card_type,subtype,evidence) VALUES (')
    w('  %s, %s, %s, %s, %s, %s);' % (
        q(new_id), q('published-record:%d' % new_id), q(json.dumps(mc, ensure_ascii=False)),
        q(row['card_type']), 'NULL' if row['subtype'] is None else q(row['subtype']), q(row['evidence'])))
    w('')
    w('-- ② 池成员（gameplayer_id.serial = 0 是硬规则）')
    w('INSERT OR REPLACE INTO growth_members(pool,card,payload) VALUES (%s,%s,%s);' % (
        q(pool), q(new_id), q(json.dumps(gm, ensure_ascii=False))))
    w('')
    w('-- ③ 实例（serial 从 growth_state.serial 递增取号）')
    w('INSERT OR REPLACE INTO gameplayers(id,serial,json,source,acquired_at) VALUES (%s,%d,%s,%s,%s);' % (
        q(new_id), next_serial, q(json.dumps(gp, ensure_ascii=False)), q('addcard-tool'),
        q('2026-12-04T00:00:00.000000+00:00')))
    w("UPDATE growth_state SET value=%s WHERE key='serial';" % q(next_serial))
    w('')
    if ps is not None:
        w('-- ④ 池权重（游戏按 pack 权重决定这张卡在不在池里）')
        w('UPDATE growth_state SET value=%s WHERE key=%s;' % (
            q(json.dumps(ps, ensure_ascii=False)), q('pool-settings:' + pool)))
    else:
        w('-- ④ 池权重：growth_state 里没有 pool-settings:%s，需先建池（见 ef27-card-pool）' % pool)
    w('')
    w('-- ⑤ 不写的表：growth_publications / growth_drafts（本存档 0 行，不是登记处）；')
    w('--   growth_consumed 只在「从池里抽到」时写；warehouse 只在解约后写；careerplan 是加点记录。')
    w('COMMIT;')
    w('')
    w('-- 核验：')
    w("SELECT (SELECT count(*) FROM managed_cards) AS managed_cards,")
    w("       (SELECT count(*) FROM growth_members) AS growth_members,")
    w("       (SELECT count(*) FROM gameplayers)   AS gameplayers,")
    w("       (SELECT count(*) FROM warehouse)     AS warehouse,")
    w("       (SELECT count(*) FROM managed_cards WHERE card_id=%s) AS new_card;" % q(new_id))

    sql = '\n'.join(L)
    out = a.out or os.path.join(os.path.dirname(__file__), '_data', 'exports', 'emit-card-%d.sql' % new_id)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, 'w', encoding='utf-8') as f:
        f.write(sql)
    print(sql)
    print('\n[written] %s' % out)

    if a.apply:
        cur.executescript(sql)
        con.commit()
        print('[applied] 已写入 %s' % DB)


if __name__ == '__main__':
    main()
