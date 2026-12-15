# -*- coding: utf-8 -*-
r"""为「工坊卡实验」在存档里种一行卡定义 + 一行池成员（复制模板卡 Kane 的整行）。

只写两张表：managed_cards、growth_members。不动 gameplayers（那张交给 addcard.add_cards）。
写前把存档（含 -wal/-shm）整份备份到 _data\backups\。

用法：
    $env:PYTHONDONTWRITEBYTECODE='1'
    .\python\python.exe -B work\ef27-workshop-pesdb\seed_card.py --dry
    .\python\python.exe -B work\ef27-workshop-pesdb\seed_card.py --apply
然后：
    .\python\python.exe -B -c "import sys; sys.path.insert(0,'work/ef27-add-card'); import addcard; print(addcard.add_cards([89055610056649]))"
"""
import argparse
import json
import os
import shutil
import sqlite3
import sys
import time
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
DB = os.path.join(ROOT, 'data', 'gateway', 'my-team.sqlite3')
BACKUPS = os.path.join(ROOT, '_data', 'backups')

TEMPLATE = 89055610058935        # Kane（真工坊卡）
TARGET = 89055610056649          # 本轮实验卡号
NAME = 'Test Clone'
SHORT = 'CLONE'


def backup_db():
    os.makedirs(BACKUPS, exist_ok=True)
    stamp = time.strftime('%Y%m%d-%H%M%S')
    dst = os.path.join(BACKUPS, 'my-team.%s.sqlite3' % stamp)
    shutil.copy2(DB, dst)
    for suffix in ('-wal', '-shm'):
        src = DB + suffix
        if os.path.isfile(src):
            shutil.copy2(src, dst + suffix)
    return dst


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--apply', action='store_true')
    args = ap.parse_args()

    conn = sqlite3.connect(DB, timeout=5)
    try:
        row = conn.execute('select card_id, fingerprint, payload, card_type, subtype, evidence '
                           'from managed_cards where card_id=?', (str(TEMPLATE),)).fetchone()
        if not row:
            raise SystemExit('模板卡不在 managed_cards 里')
        exists = conn.execute('select count(*) from managed_cards where card_id=?', (str(TARGET),)).fetchone()[0]
        print('template fingerprint =', row[1])
        print('target already in managed_cards =', bool(exists))

        payload = json.loads(row[2])
        print('template payload keys =', len(payload))
        for key in ('name', 'name_en', 'player_name', '_personal_player_uuid',
                    '_personal_design_revision', '_studio_custom_skill_protocol'):
            print('   %-28s %s' % (key, str(payload.get(key))[:60]))

        new_payload = json.loads(json.dumps(payload))
        for key in ('name', 'name_en', 'player_name'):
            new_payload[key] = NAME if key != 'player_name' else NAME
        new_payload['_personal_player_uuid'] = str(uuid.uuid4())
        new_payload['_studio_native_status'] = 'seed-by-pesdb-test'

        member = conn.execute('select pool, card, payload from growth_members where card=?',
                              (str(TEMPLATE),)).fetchone()
        if not member:
            raise SystemExit('模板卡不在 growth_members 里')
        m_payload = json.loads(member[2])
        print('template pool =', member[0], 'member payload keys =', len(m_payload))
        new_m_payload = json.loads(json.dumps(m_payload))
        new_m_payload['gameplayer_id'] = {'id': TARGET, 'serial': 0}
        if isinstance(new_m_payload.get('card'), (int, str)):
            new_m_payload['card'] = TARGET

        if not args.apply:
            print('DRY RUN — 没有写盘')
            return

        bak = backup_db()
        print('backup ->', os.path.relpath(bak, ROOT))

        cur = conn.cursor()
        cur.execute('insert into managed_cards(card_id, fingerprint, payload, card_type, subtype, evidence) '
                    'values (?,?,?,?,?,?)',
                    (str(TARGET), 'published-record:%d' % TARGET,
                     json.dumps(new_payload, ensure_ascii=False, separators=(',', ':')),
                     row[3], row[4], 'Windows authored record'))
        cur.execute('insert into growth_members(pool, card, payload) values (?,?,?)',
                    (member[0], str(TARGET),
                     json.dumps(new_m_payload, ensure_ascii=False, separators=(',', ':'))))
        conn.commit()

        print('inserted: managed_cards=1  growth_members=1')
        for q, label in (('select count(*) from managed_cards', 'managed_cards'),
                         ('select count(*) from growth_members', 'growth_members'),
                         ('select count(*) from gameplayers', 'gameplayers'),
                         ('select count(*) from warehouse', 'warehouse')):
            print('   %-14s %d' % (label, conn.execute(q).fetchone()[0]))
        got = conn.execute('select card_id, fingerprint from managed_cards where card_id=?', (str(TARGET),)).fetchone()
        print('verify managed_cards ->', got)
        got2 = conn.execute('select pool, card from growth_members where card=?', (str(TARGET),)).fetchone()
        print('verify growth_members ->', got2)
    finally:
        conn.close()


if __name__ == '__main__':
    main()
