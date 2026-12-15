# -*- coding: utf-8 -*-
"""备份管理与清理（2026-12-13）：只读体检 + 长期保留标记 + 删除前核验。

边界（用户定）：
  · **不改**自动轮转（`store.prune_backups` / 基线1+最新2）、**不改** `store.rollback`；
  · 删除只允许「未保留」的备份，且删除前必须重新核验 cpk/save 配对与内容；
  · 受保护备份在**业务层**拦截（不是靠界面藏按钮）；
  · 只删这一对备份自己的文件，不动其它备份；
  · 保留标记与备份目录**同域**（`<备份目录>/pins.json`），测试目录自带标记，不会串到正式目录。

配对来源：备份目录下的文件名（`*.stamp.bak` + `my-team.*.stamp.sqlite3`），
老备份的 cpk/save 戳不同（3 分钟内）按近似配对，与 `store.backup_pairs()` 语义一致。
"""
import hashlib
import json
import os
import re
import sqlite3
import time
from pathlib import Path

import store

DIR = Path(store.BACKUP_DIR)
CPK_RE = re.compile(r'^.+\.(?P<stamp>\d{8}-\d{6})\.bak$')
SAVE_RE = re.compile(r'^my-team\.(?P<tag>[^.]+)\.(?P<stamp>\d{8}-\d{6})\.sqlite3$')
TEST_CARDS = {89035745795415}

# 内置恢复点：即使 pins.json 丢了也不许删（业务层硬拦截）
ALWAYS_PROTECTED = {
    '20261213-160821': '内置恢复点：测试前状态（2 组件、无测试卡）',
    '20261211-121959': '内置恢复点：原始基线',
}


# ---------------------------------------------------------------- 保留标记（目录同域）

def _pin_path(base=None):
    return Path(base or DIR) / 'pins.json'


def load_pins(base=None):
    try:
        with open(_pin_path(base), encoding='utf-8') as fh:
            doc = json.load(fh)
        return doc if isinstance(doc, dict) else {}
    except (OSError, ValueError):
        return {}


def _save_pins(doc, base=None):
    path = _pin_path(base)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = str(path) + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def pin(stamp, reason='长期保留', base=None):
    doc = load_pins(base)
    doc[str(stamp)] = {'reason': reason, 'at': time.strftime('%Y-%m-%dT%H:%M:%S')}
    _save_pins(doc, base)
    return doc[str(stamp)]


def unpin(stamp, base=None):
    doc = load_pins(base)
    item = doc.pop(str(stamp), None)
    _save_pins(doc, base)
    return item


def pin_info(stamp, base=None):
    item = load_pins(base).get(str(stamp))
    if item:
        return item
    if str(stamp) in ALWAYS_PROTECTED:
        return {'reason': ALWAYS_PROTECTED[str(stamp)], 'builtin': True}
    return None


# ---------------------------------------------------------------- 扫描配对

def _stamp_time(stamp):
    try:
        return time.strftime('%Y-%m-%d %H:%M:%S',
                             time.strptime(stamp, '%Y%m%d-%H%M%S'))
    except ValueError:
        return ''


def _time_of(stamp):
    try:
        return time.mktime(time.strptime(stamp, '%Y%m%d-%H%M%S'))
    except ValueError:
        return 0


def scan(base=None):
    """{'stamp': {'stamp','at','cpk','save','approx','complete',...}}"""
    base = Path(base or DIR)
    out = {}
    try:
        names = os.listdir(base)
    except OSError:
        return []
    for name in names:
        path = base / name
        if not path.is_file():
            continue
        m = CPK_RE.match(name)
        if m:
            item = out.setdefault(m.group('stamp'), {'stamp': m.group('stamp'),
                                                     'cpk': [], 'save': []})
            item['cpk'].append(path)
            continue
        m = SAVE_RE.match(name)
        if m:
            item = out.setdefault(m.group('stamp'), {'stamp': m.group('stamp'),
                                                     'cpk': [], 'save': []})
            item['save'].append(path)

    exact, cpk_only, save_only = {}, {}, {}
    for stamp, item in out.items():
        if item['cpk'] and item['save']:
            exact[stamp] = item
        elif item['cpk']:
            cpk_only[stamp] = item
        elif item['save']:
            save_only[stamp] = item

    # 老备份：cpk 在前、save 在后 ≤180s → 近似配对
    for cstamp in sorted(cpk_only):
        for sstamp in sorted(save_only):
            delta = _time_of(sstamp) - _time_of(cstamp)
            if 0 <= delta <= 180:
                item = cpk_only.pop(cstamp)
                item['save'] = save_only.pop(sstamp)['save']
                item['save_stamp'] = sstamp
                item['approx'] = True
                exact[cstamp] = item
                break

    pairs = []
    for stamp, item in list(cpk_only.items()) + list(save_only.items()):
        item.setdefault('approx', False)
        item.setdefault('save_stamp', stamp if item['save'] else '')
        pairs.append(item)
    for stamp, item in exact.items():
        item.setdefault('approx', False)
        item.setdefault('save_stamp', stamp if item['save'] else '')
        pairs.append(item)

    for item in pairs:
        item['at'] = _stamp_time(item['stamp'])
        item['files'] = sorted(item['cpk'] + item['save'],
                               key=lambda p: (p.suffix not in ('.bak', '.sqlite3'), p.name))
        item['size'] = sum(f.stat().st_size for f in item['files'])
        info = pin_info(item['stamp'], base)
        item['pin'] = info
        item['protected'] = bool(info)
        item['complete'] = bool(item['cpk']) and bool(item['save'])
    pairs.sort(key=lambda p: p['stamp'], reverse=True)
    return pairs


def pair(stamp, base=None):
    for item in scan(base):
        if item['stamp'] == str(stamp):
            return item
    return None


# ---------------------------------------------------------------- 核验

def _cpk_summary(path):
    raw = path.read_bytes()
    c = store._nc().Cpk(raw)
    nc = store._nc()
    ids = store.player_ids(nc.unwrap(c.read(store.PLAYER)))
    araw = nc.unwrap(c.read(store.APPEARANCE))
    vraw = nc.unwrap(c.read(store.VD))
    components = {int(x['card_id']) for x in store.load_components()}
    found = sorted(components & set(ids))
    custom = sorted(cid for cid in ids if store.is_workshop(cid))
    return {
        'size': len(raw),
        'sha256': hashlib.sha256(raw).hexdigest(),
        'players': len(ids),
        'appearance': len(araw) // store.APP_REC,
        'vd_bytes': len(vraw),
        'vd_tail': len(vraw) % store.VD_GROUP,
        'components_found': found,
        'components_missing': sorted(components - set(ids)),
        'custom_count': len(custom),
        'test_cards': sorted(TEST_CARDS & set(ids)),
    }


def _save_summary(path):
    con = sqlite3.connect('file:%s?mode=ro' % Path(path).as_posix(), uri=True)
    try:
        managed = {int(r[0]) for r in con.execute('select card_id from managed_cards')}
        team = {int(r[0]) for r in con.execute('select id from gameplayers')}
        components = {int(x['card_id']) for x in store.load_components()}
        return {
            'size': Path(path).stat().st_size,
            'managed': len(managed),
            'gameplayers': len(team),
            'components_found': sorted(components & managed),
            'components_missing': sorted(components - managed),
            'test_cards': sorted(TEST_CARDS & managed),
        }
    finally:
        con.close()


def verify(stamp, base=None):
    """核验一对备份：cpk 能解析且三表对齐、存档可读；缺当前组件只算提示。"""
    item = pair(stamp, base)
    result = {'stamp': str(stamp), 'ok': False, 'errors': [], 'warnings': [],
              'cpk': None, 'save': None,
              'protected': bool(item and item['protected']),
              'pin': item['pin'] if item else None}
    if item is None:
        result['errors'].append('找不到这一份备份')
        return result
    if not item['cpk'] or not item['save']:
        result['errors'].append('配对不完整：cpk %d 份 / 存档 %d 份'
                                % (len(item['cpk']), len(item['save'])))
        return result
    try:
        cpk = _cpk_summary(item['cpk'][0])
        result['cpk'] = cpk
        if cpk['players'] <= 0:
            result['errors'].append('CPK 里没有球员记录')
        if cpk['appearance'] != cpk['players']:
            result['errors'].append('外观表与 Player.bin 不对齐：%d vs %d'
                                    % (cpk['appearance'], cpk['players']))
        if cpk['vd_tail']:
            result['errors'].append('VD 残尾 %d B' % cpk['vd_tail'])
        if cpk['components_missing']:
            result['warnings'].append('cpk 不含当前组件：%s' % cpk['components_missing'])
    except Exception as exc:                  # noqa: BLE001
        result['errors'].append('CPK 读不了：%s' % exc)
    try:
        save = _save_summary(item['save'][0])
        result['save'] = save
        if save['components_missing']:
            result['warnings'].append('存档不含当前组件定义：%s' % save['components_missing'])
    except Exception as exc:                  # noqa: BLE001
        result['errors'].append('存档读不了：%s' % exc)
    result['ok'] = not result['errors']
    return result


# ---------------------------------------------------------------- 删除（业务层保护）

def delete(stamp, base=None, dry_run=True):
    """删除一对备份：受保护（含内置恢复点）拒绝；删除前**重新核验**；只删这一对。"""
    stamp = str(stamp)
    item = pair(stamp, base)
    plan = {'stamp': stamp, 'ok': False, 'dry_run': bool(dry_run), 'error': None,
            'files': [], 'freed': 0, 'verify': None}
    if item is None:
        plan['error'] = '找不到 %s 这一份备份' % stamp
        return plan
    if item['protected']:
        reason = (item['pin'] or {}).get('reason') or '长期保留'
        plan['error'] = '受保护（%s）：%s' % (stamp, reason)
        return plan
    if not item['complete']:
        plan['error'] = '配对不完整，拒绝删除（cpk %d / save %d）' % (
            len(item['cpk']), len(item['save']))
        return plan
    check = verify(stamp, base)
    plan['verify'] = check
    if not check['ok']:
        plan['error'] = '删除前核验失败：' + '；'.join(check['errors'][:4])
        return plan
    files = list(item['files'])
    for extra in ('-wal', '-shm'):
        for f in item['save']:
            side = Path(str(f) + extra)
            if side.is_file():
                files.append(side)
    plan['files'] = [str(f) for f in files]
    plan['freed'] = sum(f.stat().st_size for f in files if f.exists())
    if dry_run:
        plan['ok'] = True
        return plan
    removed, errors = [], []
    for f in files:
        try:
            f.unlink()
            removed.append(str(f))
        except OSError as exc:
            errors.append('%s：%s' % (f.name, exc))
    plan['removed'] = removed
    if errors:
        plan['error'] = '部分文件删不掉：' + '；'.join(errors[:3])
        return plan
    plan['ok'] = True
    return plan


# ---------------------------------------------------------------- 体检报告

def audit(base=None, full=False):
    items = []
    for item in scan(base):
        row = {'stamp': item['stamp'], 'at': item['at'],
               'size': item['size'], 'protected': item['protected'],
               'pin': item['pin'], 'complete': item['complete'],
               'approx': item.get('approx'),
               'save_stamp': item.get('save_stamp'),
               'cpk_files': [f.name for f in item['cpk']],
               'save_files': [f.name for f in item['save']]}
        if full:
            check = verify(item['stamp'], base)
            row['verify_ok'] = check['ok']
            row['errors'] = check['errors']
            row['warnings'] = check['warnings']
            row['cpk'] = check['cpk']
            row['save'] = check['save']
        items.append(row)
    return items
