# -*- coding: utf-8 -*-
r"""教练联动编辑器：查看 / 新增 CoachLink 记录 / 改教练槽位。

数据（已核实）
  game\cpk\dt870_console_win.cpk
    common/etc/pesdb/Coach.bin    176 B/条，id@+0(u64)，四个 10 位槽位 bit 160/148/128/138
    common/etc/pesdb/CoachLink.bin 8 B/条：
        id          = b0 | ((b1 & 3) << 8)      10 位
        src_style   = b1 >> 2                   核心风格（native-playing-styles.json）
        tgt_style   = b2 & 31                   关键风格
        positions   = bit21..55                 位置位（见 SRC_BITS/TGT_BITS）
        bit46       = condition（双人逼抢类）

用法
  # 看教练
  python -B work\ef27-coach-link\coach_link_edit.py --list --grep 607162

  # 看联动定义（风格/位置）
  python -B work\ef27-coach-link\coach_link_edit.py --show-link 493

  # 新增一条自定义联动：复制 493，改用新 id 1005
  python -B work\ef27-coach-link\coach_link_edit.py --add-link --id 1005 --copy-link 493

  # 或者手写：核心 创意指挥官(14) AMF(8) → 关键 偷猎者(1) CF(12)
  python -B work\ef27-coach-link\coach_link_edit.py --add-link --id 1006 \
      --src-style 14 --src-pos AMF --tgt-style 1 --tgt-pos CF

  # 把 Luis Enrique 的 Link1 指到自定义联动
  python -B work\ef27-coach-link\coach_link_edit.py --coach 607162 --slot 2 --link 1006 --apply

  加 --apply 才写盘；写盘前自动整包备份，并同步 data\gateway\my-team.sqlite3。
"""
import argparse
import json
import os
import shutil
import sqlite3
import struct
import sys
import time

import save_backup

HERE = os.path.dirname(os.path.abspath(__file__))


def _find_root(start):
    """找含 game/cpk 与 data 的游戏根；被别的工具 vendor 到更深的目录也能定位。"""
    env = os.environ.get('EF27_GAME_ROOT')
    if env and os.path.isdir(os.path.join(env, 'game', 'cpk')):
        return os.path.abspath(env)
    d = start
    for _ in range(8):
        if os.path.isdir(os.path.join(d, 'game', 'cpk')) and os.path.isdir(os.path.join(d, 'data')):
            return d
        parent = os.path.dirname(d)
        if parent == d:
            break
        d = parent
    return os.path.abspath(os.path.join(start, '..', '..'))


ROOT = _find_root(HERE)
sys.path.insert(0, os.path.join(ROOT, 'runtime'))
import native_cpk as nc  # noqa: E402

PESDB = 'common/etc/pesdb/'
COACH = PESDB + 'Coach.bin'
LINK = PESDB + 'CoachLink.bin'
REC = 176
SLOT_BITS = (160, 148, 128, 138)
SLOT_NAMES = ('属性1', '属性2', 'Link1', 'Link2')
SAVE = os.path.join(ROOT, 'data', 'gateway', 'my-team.sqlite3')
BACKUPS = os.path.join(ROOT, '_data', 'backups')

POS_NAMES = ('GK', 'CB', 'LB', 'RB', 'DMF', 'CMF', 'LMF', 'RMF', 'AMF', 'LWF', 'RWF', 'SS', 'CF')
POS = {i: n for i, n in enumerate(POS_NAMES)}

# 位置位表：bit -> 该 bit 代表的位置集合（原生 32 条反推，32/32 命中）
SRC_BITS = {23: [5], 25: [9, 10], 27: [2, 3], 29: [6, 7], 31: [11], 34: [1],
            36: [4], 38: [12], 39: [2, 3], 41: [6, 7], 44: [8], 48: [9, 10]}
TGT_BITS = {22: [5], 24: [9, 10], 26: [2, 3], 28: [12], 30: [6, 7], 35: [4],
            37: [2, 3], 40: [6, 7], 42: [2, 3], 43: [8], 49: [9, 10]}
GROUPS = ({1}, {2, 3}, {4}, {5}, {6, 7}, {8}, {9, 10}, {11}, {12})


def load_cpk(path):
    with open(path, 'rb') as fh:
        return nc.Cpk(fh.read())


def styles_table():
    p = os.path.join(ROOT, 'studio', 'pc-resources', 'native-playing-styles.json')
    return {r['id']: r for r in json.load(open(p, encoding='utf-8'))['rows']}


def link_records(cpk):
    data = nc.unwrap(cpk.read(LINK))
    out = {}
    for i in range(0, len(data), 8):
        r = data[i:i + 8]
        out[r[0] | ((r[1] & 3) << 8)] = r
    return out, bytearray(data)


def decode(rec, sty):
    v = int.from_bytes(rec, 'little')
    s, t = set(), set()
    unk = []
    for bit in range(21, 56):
        if not (v >> bit) & 1:
            continue
        if bit in SRC_BITS:
            s.update(SRC_BITS[bit])
        elif bit in TGT_BITS:
            t.update(TGT_BITS[bit])
        elif bit != 46:
            unk.append(bit)
    ss, ts = rec[1] >> 2, rec[2] & 31

    def nm(i):
        r = sty.get(i)
        return f'{i} {r["label"]}' if r else f'{i} ?'
    return dict(src_style=ss, tgt_style=ts,
                src_style_name=nm(ss), tgt_style_name=nm(ts),
                src_pos=sorted(s), tgt_pos=sorted(t),
                condition=bool((v >> 46) & 1), unknown=unk)


def fmt_pos(ps):
    return '/'.join(POS[p] for p in ps) if ps else '-'


def parse_pos(text):
    if not text:
        return set()
    out = set()
    for part in text.replace('/', ',').replace(' ', ',').split(','):
        part = part.strip().upper()
        if not part:
            continue
        if part.isdigit():
            out.add(int(part))
        elif part in POS_NAMES:
            out.add(POS_NAMES.index(part))
        else:
            raise SystemExit(f'不认识的位置 {part}')
    return out


def bit_for(group, table):
    for bit, ps in table.items():
        if set(ps) == group:
            return bit
    raise SystemExit(f'位置组 {sorted(group)} 没有对应的位')


def build_record(lid, src_style, src_pos, tgt_style, tgt_pos, condition=False):
    if not (1 <= lid <= 1023):
        raise SystemExit('联动 id 必须在 1..1023')
    for group in (src_pos, tgt_pos):
        if group and set(group) not in GROUPS:
            raise SystemExit(f'位置 {sorted(group)} 不是受支持的组合；可用：'
                             + ', '.join(fmt_pos(g) for g in GROUPS))
    v = lid | (src_style << 10) | ((tgt_style & 31) << 16)
    # 每个位置组在原生表里可能占 1～3 个位（例如 LB/RB = bit27 + bit39），
    # 只要该位的整组位置都被请求，就把这些位都置上。
    for bit, ps in SRC_BITS.items():
        if set(ps) <= set(src_pos):
            v |= 1 << bit
    for bit, ps in TGT_BITS.items():
        if set(ps) <= set(tgt_pos):
            v |= 1 << bit
    if condition:
        v |= 1 << 46
    return v.to_bytes(8, 'little')


def coach_offsets(data):
    return {struct.unpack_from('<Q', data, i)[0]: i for i in range(0, len(data) - REC + 1, REC)}


def get_slots(data, off):
    v = int.from_bytes(data[off:off + REC], 'little')
    return [(v >> b) & 0x3FF for b in SLOT_BITS]


def set_slot(data, off, slot, value):
    bit = SLOT_BITS[slot]
    rec = int.from_bytes(data[off:off + REC], 'little')
    rec = (rec & ~(0x3FF << bit)) | ((value & 0x3FF) << bit)
    data[off:off + REC] = rec.to_bytes(REC, 'little')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--cpk', default=os.path.join(ROOT, 'game', 'cpk', 'dt870_console_win.cpk'))
    ap.add_argument('--list', action='store_true')
    ap.add_argument('--grep', default='')
    ap.add_argument('--show-link', type=int)
    ap.add_argument('--add-link', action='store_true')
    ap.add_argument('--edit-link', type=int, help='改写已有联动的内容（id 不变）')
    ap.add_argument('--slots', default='', help='一次改多个槽位，如 "2=8,3=565"')
    ap.add_argument('--id', type=int)
    ap.add_argument('--copy-link', type=int)
    ap.add_argument('--src-style', type=int)
    ap.add_argument('--src-pos', default='')
    ap.add_argument('--tgt-style', type=int)
    ap.add_argument('--tgt-pos', default='')
    ap.add_argument('--condition', action='store_true')
    ap.add_argument('--coach', type=int)
    ap.add_argument('--slot', type=int, choices=(2, 3))
    ap.add_argument('--link', type=int)
    ap.add_argument('--apply', action='store_true')
    args = ap.parse_args()

    cfg = load_cpk(args.cpk)
    coach_blob = cfg.read(COACH)
    coach_plain = bytearray(nc.unwrap(coach_blob))
    links, link_plain = link_records(cfg)
    sty = styles_table()
    changed = {}

    if args.show_link is not None:
        rec = links.get(args.show_link)
        if not rec:
            raise SystemExit(f'没有联动 {args.show_link}')
        d = decode(rec, sty)
        print(f'{args.show_link}: {rec.hex(" ")}')
        print(f'  核心 {d["src_style_name"]} · {fmt_pos(d["src_pos"])}')
        print(f'  关键 {d["tgt_style_name"]} · {fmt_pos(d["tgt_pos"])}')
        print(f'  condition={d["condition"]} unknown={d["unknown"]}')
        return

    if args.list:
        offsets = coach_offsets(coach_plain)
        keys = sorted(offsets)
        if args.grep:
            keys = [k for k in keys if args.grep.lower() in str(k)]
        print(f'{args.cpk}: {len(offsets)} 名教练, {len(links)} 条联动')
        for cid in keys:
            slots = get_slots(coach_plain, offsets[cid])
            print(f'{cid:>16} slots={slots}')
            for i in (2, 3):
                rec = links.get(slots[i])
                if not rec:
                    continue
                d = decode(rec, sty)
                print(f'    {SLOT_NAMES[i]} {slots[i]:>4}: {d["src_style_name"]} · {fmt_pos(d["src_pos"])}'
                      f'  ->  {d["tgt_style_name"]} · {fmt_pos(d["tgt_pos"])}'
                      f'{"  [condition]" if d["condition"] else ""}')
        return

    if args.add_link:
        if args.id is None:
            raise SystemExit('--add-link 需要 --id')
        if args.id in links:
            raise SystemExit(f'联动 {args.id} 已存在：{links[args.id].hex(" ")}')
        if args.copy_link is not None:
            src = links.get(args.copy_link)
            if not src:
                raise SystemExit(f'模板联动 {args.copy_link} 不存在')
            rec = build_record(args.id, src[1] >> 2, set(), src[2] & 31, set(),
                               bool((int.from_bytes(src, 'little') >> 46) & 1))
            # 直接复制位置位（含 32/45 等作者位），只换 id
            v = (int.from_bytes(src, 'little') & ~0x3FF) | args.id
            rec = v.to_bytes(8, 'little')
            print(f'复制联动 {args.copy_link} -> {args.id}: {rec.hex(" ")}')
        else:
            if None in (args.src_style, args.tgt_style):
                raise SystemExit('自定义联动需要 --src-style / --tgt-style（或 --copy-link）')
            rec = build_record(args.id, args.src_style, parse_pos(args.src_pos),
                               args.tgt_style, parse_pos(args.tgt_pos), args.condition)
            print(f'新建联动 {args.id}: {rec.hex(" ")}')
        d = decode(rec, sty)
        print(f'  核心 {d["src_style_name"]} · {fmt_pos(d["src_pos"])}')
        print(f'  关键 {d["tgt_style_name"]} · {fmt_pos(d["tgt_pos"])}')
        print(f'  condition={d["condition"]} unknown={d["unknown"]}')
        link_plain = link_plain + rec
        links[args.id] = rec
        wrapped = nc.wrap(link_plain, cfg.read(LINK))
        assert nc.unwrap(wrapped) == link_plain
        changed[LINK] = wrapped

    if args.edit_link is not None:
        lid = args.edit_link
        old = links.get(lid)
        if not old:
            raise SystemExit(f'联动 {lid} 不存在')
        rec = bytearray(old)
        if args.src_style is not None:
            rec[1] = (rec[1] & 3) | (args.src_style << 2)
        if args.tgt_style is not None:
            rec[2] = (rec[2] & 0xE0) | (args.tgt_style & 31)
        if args.condition:
            v = int.from_bytes(rec, 'little') | (1 << 46)
            rec = bytearray(v.to_bytes(8, 'little'))
        if args.src_pos or args.tgt_pos:
            v = int.from_bytes(rec, 'little')
            v &= ~(((1 << 56) - 1) ^ ((1 << 21) - 1))  # 清 bit21..55
            if args.condition:
                v |= 1 << 46
            sp = parse_pos(args.src_pos) if args.src_pos else set(
                decode(rec, sty)['src_pos'])
            tp = parse_pos(args.tgt_pos) if args.tgt_pos else set(
                decode(rec, sty)['tgt_pos'])
            for bit, ps in SRC_BITS.items():
                if set(ps) <= sp:
                    v |= 1 << bit
            for bit, ps in TGT_BITS.items():
                if set(ps) <= tp:
                    v |= 1 << bit
            rec = bytearray(v.to_bytes(8, 'little'))
        rec = bytes(rec)
        print(f'改写联动 {lid}: {old.hex(" ")} -> {rec.hex(" ")}')
        d = decode(rec, sty)
        print(f'  核心 {d["src_style_name"]} · {fmt_pos(d["src_pos"])}')
        print(f'  关键 {d["tgt_style_name"]} · {fmt_pos(d["tgt_pos"])}')
        print(f'  condition={d["condition"]} unknown={d["unknown"]}')
        for i in range(0, len(link_plain), 8):
            if (link_plain[i] | ((link_plain[i + 1] & 3) << 8)) == lid:
                link_plain[i:i + 8] = rec
                break
        links[lid] = rec
        wrapped = nc.wrap(bytes(link_plain), cfg.read(LINK))
        assert nc.unwrap(wrapped) == bytes(link_plain)
        changed[LINK] = wrapped

    if args.coach is not None:
        targets = []
        if args.slots:
            for part in args.slots.split(','):
                s, v = part.split('=')
                targets.append((int(s), int(v)))
        else:
            if args.slot is None or args.link is None:
                raise SystemExit('--coach 需要 --slot/--link 或 --slots "2=8,3=565"')
            targets.append((args.slot, args.link))
        offsets = coach_offsets(coach_plain)
        if args.coach not in offsets:
            raise SystemExit(f'Coach.bin 里没有教练 {args.coach}')
        off = offsets[args.coach]
        before = get_slots(coach_plain, off)
        print(f'教练 {args.coach} 当前 {before}')
        for slot, link in targets:
            if link not in links:
                raise SystemExit(f'联动 {link} 不存在（先用 --add-link）')
            if before[slot] != link:
                set_slot(coach_plain, off, slot, link)
                before[slot] = link
        after = get_slots(coach_plain, off)
        print(f'  目标槽位 -> {after}')
        wrapped = nc.wrap(bytes(coach_plain), coach_blob)
        assert nc.unwrap(wrapped) == bytes(coach_plain)
        changed[COACH] = wrapped

    if not changed:
        print('没有改动。')
        return

    out = cfg.replace(changed)
    c2 = nc.Cpk(out)
    for name, blob in changed.items():
        assert c2.read(name) == blob, f'{name} 回读不一致'
    print(f'cpk {len(cfg.raw)} -> {len(out)}')

    if not args.apply:
        print('DRY RUN —— 没有写盘。加 --apply 写入。')
        return

    os.makedirs(BACKUPS, exist_ok=True)
    stamp = time.strftime('%Y%m%d-%H%M%S')
    bak = os.path.join(BACKUPS, os.path.basename(args.cpk) + f'.coachlink-{stamp}.bak')
    shutil.copy2(args.cpk, bak)
    tmp = args.cpk + '.new'
    with open(tmp, 'wb') as fh:
        fh.write(out)
    shutil.move(tmp, args.cpk)
    print('已写', args.cpk)
    print('备份', bak)

    if args.coach is not None and os.path.exists(SAVE):
        con = sqlite3.connect(SAVE)
        row = con.execute('SELECT json FROM coaches WHERE coach_id=?', (args.coach,)).fetchone()
        if row:
            doc = json.loads(row[0])
            ids = doc.get('ability_id')
            if isinstance(ids, list) and len(ids) == 4:
                save_backup.backup(SAVE, BACKUPS,
                                   'my-team.sqlite3.coachlink-{stamp}.bak',
                                   glob_pattern='my-team.sqlite3.coachlink-*.bak')
                for slot, link in targets:
                    ids[slot] = link
                con.execute('UPDATE coaches SET json=? WHERE coach_id=?',
                            (json.dumps(doc, ensure_ascii=False), args.coach))
                con.commit()
                print('存档 ability_id =', ids)
        con.close()
    print('完成，重启游戏生效。')


if __name__ == '__main__':
    main()
