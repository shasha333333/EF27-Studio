# -*- coding: utf-8 -*-
r"""存档侧公共库：加卡实例 / 删卡级联 / 备份。

从 `work\ef27-add-card\addcard.py` 抽出的最小集合（2026-12-11），
让 card-lab 这类工具不必依赖加卡器本体（工具之间不再互相 import）。

    add_instance(card_id)      # 按 managed_cards 里的 payload 建实例，分配 serial，推进计数
    remove_instances(ids)      # 级联删除（gameplayers/careerplan/warehouse/squads/meta）
    backup(tag)                # 主库 + -wal + -shm 整份备份
"""
import json
import os
import shutil
import sqlite3
import time

HERE = os.path.dirname(os.path.abspath(__file__))


def _find_root(start):
    env = os.environ.get('EF27_GAME_ROOT')
    if env and os.path.isdir(os.path.join(env, 'game', 'cpk')):
        return os.path.abspath(env)
    hint = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(start)))), 'root-path.txt')
    try:
        with open(hint, encoding='utf-8') as fh:
            raw = fh.read().strip().strip('"')
    except OSError:
        raw = ''
    if raw and os.path.isfile(os.path.join(raw, 'data', 'gateway', 'my-team.sqlite3')):
        return os.path.abspath(raw)
    d = start
    for _ in range(8):
        if os.path.isfile(os.path.join(d, 'data', 'gateway', 'my-team.sqlite3')):
            return d
        parent = os.path.dirname(d)
        if parent == d:
            break
        d = parent
    raise RuntimeError('找不到游戏根目录（需要 data/gateway/my-team.sqlite3）：设置 EF27_GAME_ROOT 或在 Studio 根目录写 root-path.txt')


ROOT = _find_root(HERE)
STUDIO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(HERE))))    # 开发树：EF27-Studio
SAVE = os.path.join(ROOT, 'data', 'gateway', 'my-team.sqlite3')
BACKUP_DIR = os.path.join(STUDIO, 'data', 'backups')


def connect(readonly=False):
    if readonly:
        try:
            con = sqlite3.connect('file:%s?mode=ro' % SAVE.replace('\\', '/'), uri=True, timeout=5)
            con.execute('select 1 from sqlite_master limit 1').fetchone()
            return con
        except sqlite3.Error:
            pass
    return sqlite3.connect(SAVE, timeout=10)


def backup(tag='save'):
    os.makedirs(BACKUP_DIR, exist_ok=True)
    stamp = time.strftime('%Y%m%d-%H%M%S')
    dst = os.path.join(BACKUP_DIR, 'my-team.%s.%s.sqlite3' % (tag, stamp))
    shutil.copy2(SAVE, dst)
    for sfx in ('-wal', '-shm'):
        if os.path.isfile(SAVE + sfx):
            shutil.copy2(SAVE + sfx, dst + sfx)
    return dst


def _bump_serial(con, serials):
    if not serials:
        return
    want = max(serials) + 1
    row = con.execute("select value from growth_state where key='serial'").fetchone()
    old = int(row[0]) if row and row[0] is not None else 0
    if want > old:
        con.execute("insert or replace into growth_state(key, value) values ('serial', ?)", (str(want),))


def add_instance(card_id):
    """按 managed_cards 的定义建一条实例。返回 (card_id, serial)。"""
    card_id = int(card_id)
    bk = backup('cardlab')
    con = connect()
    try:
        row = con.execute('select payload from managed_cards where card_id=?',
                          (str(card_id),)).fetchone()
        if not row:
            raise RuntimeError('managed_cards 里没有这张卡：%d' % card_id)
        payload = json.loads(row[0])
        params = payload.get('parameters') or []
        if len(params) != 147:
            raise RuntimeError('payload.parameters 必须是 147 个 int（当前 %d）' % len(params))
        serial = (con.execute('select max(serial) from gameplayers').fetchone()[0] or 1000000) + 1
        payload['gameplayer_id'] = {'id': card_id, 'serial': serial}
        payload.setdefault('level_info', {'level': 1, 'level_limit': 40, 'exp': 0,
                                          'exp_total': 0, 'exp_to_next_level': 188})
        payload.setdefault('_careerplan_base_parameters', list(params))
        acquired = time.strftime('%Y-%m-%dT%H:%M:%S', time.gmtime()) + '.000000+00:00'
        con.execute('insert into gameplayers(id, serial, json, source, acquired_at) values (?,?,?,?,?)',
                    (card_id, serial, json.dumps(payload, ensure_ascii=False, separators=(',', ':')),
                     'addcard-tool', acquired))
        _bump_serial(con, [serial])
        con.commit()
        return card_id, serial, bk
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()


def remove_instances(card_ids):
    """级联删除这些卡的实例与引用。返回统计 dict。"""
    ids = [int(c) for c in card_ids]
    pairs = []
    con = connect(readonly=True)
    try:
        marks = ','.join('?' * len(ids))
        pairs = [(int(r[0]), int(r[1])) for r in con.execute(
            'select id, serial from gameplayers where id in (%s)' % marks, ids)]
    finally:
        con.close()
    if not pairs:
        return {'cards': 0, 'careerplan': 0, 'squads': 0, 'meta': 0, 'warehouse': 0}
    backup('cardlab-remove')
    drop = set(pairs)
    stats = {'cards': 0, 'careerplan': 0, 'squads': 0, 'meta': 0, 'warehouse': 0}
    con = connect()
    try:
        cur = con.cursor()
        for key in pairs:
            cur.execute('delete from gameplayers where id=? and serial=?', key)
            stats['cards'] += cur.rowcount
            cur.execute('delete from careerplan where id=? and serial=?', key)
            stats['careerplan'] += cur.rowcount
            try:
                cur.execute('delete from warehouse where id=? and serial=?', key)
                stats['warehouse'] += cur.rowcount
            except sqlite3.DatabaseError:
                pass
        try:
            squads = con.execute('select squad_id, json from squads').fetchall()
        except sqlite3.Error:
            squads = []
        for sid, js in squads:
            try:
                d = json.loads(js)
            except ValueError:
                continue
            pl = (d.get('squad_data') or {}).get('player_list') or []
            keep = []
            for p in pl:
                gid = (p.get('gameplayer_id') or {}) if isinstance(p, dict) else {}
                try:
                    key = (int(gid.get('id')), int(gid.get('serial')))
                except (TypeError, ValueError):
                    keep.append(p)
                    continue
                if key not in drop:
                    keep.append(p)
            if len(keep) != len(pl):
                d['squad_data']['player_list'] = keep
                con.execute('update squads set json=? where squad_id=?',
                            (json.dumps(d, ensure_ascii=False), sid))
                stats['squads'] += 1
        try:
            metas = con.execute("select key, value from meta where key like 'match_lineup_%' "
                                "or key like 'player_stats_cards_%'").fetchall()
        except sqlite3.Error:
            metas = []
        for key, value in metas:
            try:
                arr = json.loads(value)
            except ValueError:
                continue
            if not isinstance(arr, list):
                continue
            keep = []
            for p in arr:
                try:
                    hit = (isinstance(p, list) and len(p) == 2
                           and (int(p[0]), int(p[1])) in drop)
                except (TypeError, ValueError):
                    hit = False
                if not hit:
                    keep.append(p)
            if len(keep) != len(arr):
                con.execute('update meta set value=? where key=?', (json.dumps(keep), key))
                stats['meta'] += 1
        con.commit()
        return stats
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()
