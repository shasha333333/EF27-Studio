# 只读：把一张真工坊卡三份 payload 的关键字段打出来，用来写准确的 INSERT 语句
import json
import os
import sqlite3

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
DB = os.path.join(ROOT, 'data', 'gateway', 'my-team.sqlite3')
CARD = '89055610058935'
con = sqlite3.connect('file:%s?mode=ro' % DB.replace('\\', '/'), uri=True)
cur = con.cursor()

FIELDS = ['name', 'name_en', 'player_name', 'type', 'default_rarity', 'play_style',
          'additional_position', 'uniform_number', 'is_lock', 'initial_base_team_id',
          'initial_base_national_team_id', 'acquisition_date', '_overall', '_nation_id',
          '_personal_player_uuid', '_personal_design_revision', 'gameplayer_id',
          'additional_skill_id', 'initial_booster_id_list', '_studio_custom_skill_protocol']


def show(tag, raw):
    try:
        p = json.loads(raw)
    except Exception as e:
        print(tag, 'parse fail', e)
        return p if False else None
    print('---', tag)
    for k in FIELDS:
        if k in p:
            v = p[k]
            if isinstance(v, (list, dict)):
                s = json.dumps(v, ensure_ascii=False)
                if len(s) > 160:
                    s = s[:160] + '...(%d keys)' % (len(v) if isinstance(v, dict) else len(v))
            else:
                s = repr(v)
            print('  %-32s %s' % (k, s))
    extra = [k for k in p if k not in FIELDS]
    print('  other keys: %s' % ', '.join(extra))
    print('  level_info:', json.dumps(p.get('level_info'), ensure_ascii=False)[:300])
    return p


mc = cur.execute('select payload from managed_cards where card_id=?', (CARD,)).fetchone()[0]
gm = cur.execute('select payload from growth_members where card=?', (CARD,)).fetchone()[0]
gp = cur.execute('select json from gameplayers where id=?', (CARD,)).fetchone()[0]
show('managed_cards.payload', mc)
show('growth_members.payload', gm)
show('gameplayers.json', gp)

print()
print('pool of that card:',
      cur.execute('select pool from growth_members where card=?', (CARD,)).fetchone()[0])
print('serial state:', cur.execute("select value from growth_state where key='serial'").fetchone()[0])
print('max gameplayers serial:', cur.execute('select max(serial) from gameplayers').fetchone()[0])
print('count gameplayers:', cur.execute('select count(*) from gameplayers').fetchone()[0])
print('same card in growth_consumed:',
      cur.execute('select count(*) from growth_consumed where card=?', (CARD,)).fetchone()[0])
print('same id in careerplan rows:',
      cur.execute('select count(*) from careerplan where id=?', (CARD,)).fetchone()[0])
