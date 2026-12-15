# -*- coding: utf-8 -*-
r"""往 dt200 cpk 的 pesdb 表里插入一条「工坊个人球员」（实验用）。

支持两张表，按需组合（已存在的会自动跳过）：
  Player.bin                 400 B 定长记录，按卡号升序插入
  PlayerVariationDetail.bin  168 B 定长槽位，**追加到末尾**（作者工具就是这么加的）

不动 PlayerBooster.bin / filenameConvTable.csv。

用法：
    $env:PYTHONDONTWRITEBYTECODE='1'
    .\python\python.exe -B work\ef27-workshop-pesdb\add_pesdb_record.py --person 45001 --name "Test Clone" --short "CLONE" --vd
    ...同一行再加 --apply 才写盘（先整文件备份到 _data\backups\）

回滚：把 _data\backups\dt200_console_all.cpk.<时间戳>.bak 拷回 game\cpk\dt200_console_all.cpk。
"""
import argparse
import os
import shutil
import struct
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'runtime'))

import native_cpk as nc  # noqa: E402

CPK = os.path.join(ROOT, 'game', 'cpk', 'dt200_console_all.cpk')
BACKUPS = os.path.join(ROOT, '_data', 'backups')
PESDB = 'common/etc/pesdb/'
PLAYER = PESDB + 'Player.bin'
VD = PESDB + 'PlayerVariationDetail.bin'
REC = 400
VD_SLOT = 168

NAME_FIELDS = ((88, 61, False), (149, 61, True), (210, 61, False), (271, 61, True), (332, 68, False))


def card_id(person, agent=4078, style=0x50):
    return (style << 40) | (agent << 28) | person


def load(path=CPK):
    with open(path, 'rb') as fh:
        return nc.Cpk(fh.read())


def player_ids(raw):
    return [struct.unpack('<Q', raw[i * REC + 8:i * REC + 16])[0] for i in range(len(raw) // REC)]


def build_record(template, new_id, name, short):
    rec = bytearray(template)
    struct.pack_into('<Q', rec, 8, new_id)
    for off, width, is_short in NAME_FIELDS:
        text = (short if is_short else name).encode('ascii', 'replace')[:width - 1]
        rec[off:off + width] = text + b'\x00' * (width - len(text))
    return bytes(rec)


def wrap_checked(plain, orig_blob):
    blob = nc.wrap(plain, orig_blob)
    if nc.unwrap(blob) != plain:
        raise SystemExit('wrap/unwrap 往返不一致，放弃')
    return blob


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--template', type=int, default=89055610058935, help='克隆来源卡号（默认 Kane）')
    ap.add_argument('--person', type=int, default=45001)
    ap.add_argument('--name', default='Test Clone')
    ap.add_argument('--short', default='CLONE')
    ap.add_argument('--vd', action='store_true', help='同时追加 PlayerVariationDetail 槽位')
    ap.add_argument('--cpk', default=CPK, help='目标 cpk（默认基础包 dt200；游戏实际读的是更新包 dt870）')
    ap.add_argument('--apply', action='store_true')
    args = ap.parse_args()
    cpk_path = args.cpk

    new_id = card_id(args.person)
    print('new card id  %d  (0x%014X)  design=0x50 agent=4078 person=%d'
          % (new_id, new_id, args.person))

    c = load(cpk_path)
    print('target cpk  %s (%d B)' % (cpk_path, os.path.getsize(cpk_path)))
    replaced = {}

    # ---- Player.bin ----
    blob = c.read(PLAYER)
    raw = nc.unwrap(blob)
    ids = player_ids(raw)
    n0 = len(ids)
    if args.template not in ids:
        raise SystemExit('模板卡不在 Player.bin 里')
    if new_id in ids:
        print('Player.bin   已存在，跳过（当前 %d 条）' % n0)
    else:
        tmpl = raw[ids.index(args.template) * REC:(ids.index(args.template) + 1) * REC]
        rec = build_record(tmpl, new_id, args.name, args.short)
        pos = 0
        while pos < n0 and ids[pos] < new_id:
            pos += 1
        raw = raw[:pos * REC] + rec + raw[pos * REC:]
        replaced[PLAYER] = wrap_checked(raw, blob)
        print('Player.bin   insert at %d: %d -> %d 条' % (pos, n0, n0 + 1))

    # ---- PlayerVariationDetail.bin ----
    blob_v = c.read(VD)
    plain_v = nc.unwrap(blob_v)
    n_v = len(plain_v) // VD_SLOT
    vd_ids = [struct.unpack_from('<Q', plain_v, i * VD_SLOT)[0] for i in range(n_v)]
    if new_id in vd_ids:
        print('VD           已存在，跳过（当前 %d 槽）' % n_v)
    elif args.vd:
        t = vd_ids.index(args.template)
        slot = bytearray(plain_v[t * VD_SLOT:(t + 1) * VD_SLOT])
        struct.pack_into('<Q', slot, 0, new_id)
        plain_v2 = plain_v + bytes(slot)
        replaced[VD] = wrap_checked(plain_v2, blob_v)
        print('VD           append slot %d: %d -> %d 槽  (模板槽 %d)' % (n_v, n_v, n_v + 1, t))

    if not replaced:
        raise SystemExit('没有要写的东西')

    out = c.replace(replaced)
    print('cpk bytes    %d -> %d' % (len(c.raw), len(out)))

    # 写盘前自检
    c2 = nc.Cpk(out)
    diff = [k for k in c.files if c.read(k) != c2.read(k)]
    if sorted(diff) != sorted(replaced):
        raise SystemExit('自检失败：改动的条目 %r != 预期 %r' % (diff, list(replaced)))
    ids2 = player_ids(nc.unwrap(c2.read(PLAYER)))
    assert new_id in ids2 and ids2 == sorted(ids2), '自检失败：Player.bin 记录不对'
    vd2 = nc.unwrap(c2.read(VD))
    vid2 = [struct.unpack_from('<Q', vd2, i * VD_SLOT)[0] for i in range(len(vd2) // VD_SLOT)]
    print('self-check   OK  records=%d  vd_slots=%d  new_id_in_vd=%s'
          % (len(ids2), len(vid2), new_id in vid2))

    if not args.apply:
        print('DRY RUN — 没有写盘。加 --apply 才写。')
        return

    os.makedirs(BACKUPS, exist_ok=True)
    stamp = time.strftime('%Y%m%d-%H%M%S')
    bak = os.path.join(BACKUPS, os.path.basename(cpk_path) + '.%s.bak' % stamp)
    shutil.copy2(cpk_path, bak)
    print('backup       %s (%d bytes)' % (os.path.relpath(bak, ROOT), os.path.getsize(bak)))
    tmp = cpk_path + '.new'
    with open(tmp, 'wb') as fh:
        fh.write(out)
    shutil.move(tmp, cpk_path)
    print('written      %s (%d bytes)' % (os.path.relpath(cpk_path, ROOT), os.path.getsize(cpk_path)))

    c3 = load(cpk_path)
    print('reload       entries=%d records=%d vd=%d'
          % (len(c3.files), len(player_ids(nc.unwrap(c3.read(PLAYER)))),
             len(nc.unwrap(c3.read(VD))) // VD_SLOT))
    print('rollback     Copy-Item "%s" "%s" -Force' % (bak, cpk_path))


if __name__ == '__main__':
    main()
