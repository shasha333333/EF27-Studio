# -*- coding: utf-8 -*-
"""一条命令把「自定义联动」写进 cpk 并发布成游戏会收的 live 包。

做四件事：
1. 在 dt870（和 dt200）的 CoachLink.bin 里写入/覆盖一条联动定义；
2. 用 live_publish 把 dt870 同步到 Download、release 目录，并更新两处哈希登记；
3. 可选：把某个教练的 Link1/Link2 槽位指向这条联动（改存档）；
4. 全程可 dry-run，写盘前自动备份。

示例：
    python -B work\\ef27-coach-link\\set_link_live.py --id 1006 --src 18 --src-pos LWF,RWF --tgt 1 --tgt-pos CF
    python -B work\\ef27-coach-link\\set_link_live.py --id 1006 --src 18 --src-pos LWF,RWF --tgt 1 --tgt-pos CF --apply
    python -B work\\ef27-coach-link\\set_link_live.py --id 957 --src 18 --tgt 1 --coach 607162 --slot 2 --apply
"""
import argparse
import json
import os
import shutil
import sqlite3
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import coach_link_edit as cle  # noqa: E402
import live_publish  # noqa: E402

nc = cle.nc
LINK = cle.LINK
DT870 = os.path.join(cle.ROOT, 'game', 'cpk', 'dt870_console_win.cpk')
DT200 = os.path.join(cle.ROOT, 'game', 'cpk', 'dt200_console_all.cpk')
SAVE = os.path.join(cle.ROOT, 'data', 'gateway', 'my-team.sqlite3')
BACKUPS = os.path.join(cle.ROOT, '_data', 'backups')


def find_offset(plain, lid):
    for i in range(0, len(plain), 8):
        if (plain[i] | ((plain[i + 1] & 3) << 8)) == lid:
            return i
    return None


def patch_cpk(path, lid, rec, dry_run):
    cfg = cle.load_cpk(path)
    links, plain = cle.link_records(cfg)
    off = find_offset(plain, lid)
    existed = off is not None
    if existed:
        plain[off:off + 8] = rec
    else:
        plain.extend(rec)
    wrapped = nc.wrap(bytes(plain), cfg.read(LINK))
    if nc.unwrap(wrapped) != bytes(plain):
        raise RuntimeError('wrap 回读不一致: %s' % path)
    out = cfg.replace({LINK: wrapped})
    check = nc.Cpk(out)
    if nc.unwrap(check.read(LINK)) != bytes(plain):
        raise RuntimeError('replace 回读不一致: %s' % path)
    print('%s: id %s %s, %d -> %d bytes' % (
        os.path.basename(path), lid, '已存在' if existed else '新增', len(cfg.raw), len(out)))
    if not dry_run:
        os.makedirs(BACKUPS, exist_ok=True)
        stamp = time.strftime('%Y%m%d-%H%M%S')
        bak = os.path.join(BACKUPS, os.path.basename(path) + '.coachlink-%s.bak' % stamp)
        shutil.copy2(path, bak)
        tmp = path + '.new'
        with open(tmp, 'wb') as fh:
            fh.write(out)
        shutil.move(tmp, path)
        print('  写入 %s（备份 %s）' % (path, os.path.basename(bak)))


def set_save_slot(coach_id, slot, lid, dry_run):
    if not os.path.isfile(SAVE):
        print('存档不存在，跳过槽位写入')
        return
    con = sqlite3.connect(SAVE)
    row = con.execute('SELECT json FROM coaches WHERE coach_id=?', (coach_id,)).fetchone()
    if not row:
        con.close()
        raise SystemExit('存档里没有教练 %s' % coach_id)
    doc = json.loads(row[0])
    ids = doc.get('ability_id')
    if not isinstance(ids, list) or len(ids) != 4:
        con.close()
        raise SystemExit('教练 %s 的 ability_id 不合法' % coach_id)
    print('教练 %s ability_id: %s -> %s' % (coach_id, ids, ids[:slot] + [lid] + ids[slot + 1:]))
    if not dry_run:
        os.makedirs(BACKUPS, exist_ok=True)
        stamp = time.strftime('%Y%m%d-%H%M%S')
        bak = os.path.join(BACKUPS, 'my-team.sqlite3.coachlink-%s.bak' % stamp)
        shutil.copy2(SAVE, bak)
        for suffix in ('-wal', '-shm'):
            if os.path.isfile(SAVE + suffix):
                shutil.copy2(SAVE + suffix, bak + suffix)
        ids[slot] = lid
        con.execute('UPDATE coaches SET json=? WHERE coach_id=?',
                    (json.dumps(doc, ensure_ascii=False, separators=(',', ':')), coach_id))
        con.commit()
        back = json.loads(con.execute('SELECT json FROM coaches WHERE coach_id=?', (coach_id,)).fetchone()[0])
        print('  回读 ability_id =', back.get('ability_id'))
        print('  备份', os.path.basename(bak))
    con.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--id', type=int, required=True)
    ap.add_argument('--src', type=int, required=True, help='核心风格 id（见 native-playing-styles.json）')
    ap.add_argument('--src-pos', default='', help='核心位置，如 LWF,RWF；留空=不限')
    ap.add_argument('--tgt', type=int, required=True, help='关键风格 id')
    ap.add_argument('--tgt-pos', default='', help='关键位置，如 CF；留空=不限')
    ap.add_argument('--condition', action='store_true', help='双人联动（bit46）')
    ap.add_argument('--coach', type=int, help='可选：把它写进某个教练的槽位')
    ap.add_argument('--slot', type=int, choices=(2, 3), help='Link1=2 / Link2=3')
    ap.add_argument('--no-dt200', action='store_true', help='只改 dt870，不动 dt200')
    ap.add_argument('--apply', action='store_true', help='不加就是 dry-run')
    args = ap.parse_args()

    if not (1 <= args.id <= 1023):
        raise SystemExit('联动 id 必须在 1..1023')
    if (args.coach is None) != (args.slot is None):
        raise SystemExit('--coach 和 --slot 要一起给')
    if args.coach is not None and args.slot not in (2, 3):
        raise SystemExit('--slot 只能是 2 或 3')

    sp = cle.parse_pos(args.src_pos) if args.src_pos else set()
    tp = cle.parse_pos(args.tgt_pos) if args.tgt_pos else set()
    rec = cle.build_record(args.id, args.src, sp, args.tgt, tp, args.condition)
    sty = cle.styles_table()
    d = cle.decode(rec, sty)
    print('定义: %s · %s  ->  %s · %s%s' % (
        d['src_style_name'], cle.fmt_pos(d['src_pos']),
        d['tgt_style_name'], cle.fmt_pos(d['tgt_pos']),
        ' [双人]' if d['condition'] else ''))

    apply_ = args.apply
    patch_cpk(DT870, args.id, rec, not apply_)
    if not args.no_dt200:
        patch_cpk(DT200, args.id, rec, not apply_)

    if apply_:
        info = live_publish.publish()
        print('发布: live_cpk_sha256 %s -> %s (%d bytes)' % (info['old'], info['new'], info['bytes']))
        if info.get('download_sha') != info['new']:
            raise SystemExit('Download 同步校验失败')
    else:
        info = live_publish.publish(dry_run=True)
        print('发布预览: %s -> %s (%d bytes), Download 需要复制=%s' % (
            info['old'], info['new'], info['bytes'], info['download_needs_copy']))

    if args.coach is not None:
        set_save_slot(args.coach, args.slot, args.id, not apply_)

    print('完成' if apply_ else 'DRY RUN —— 加 --apply 才写盘')


if __name__ == '__main__':
    main()
