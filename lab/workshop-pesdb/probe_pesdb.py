# -*- coding: utf-8 -*-
r"""只读探测：dt200 cpk 里 pesdb 四张表相对「原版」多了什么。

用法（不要产生 __pycache__）：
    $env:PYTHONDONTWRITEBYTECODE='1'
    .\python\python.exe -B work\ef27-workshop-pesdb\probe_pesdb.py

依赖作者自己的 CPK 库 runtime\native_cpk.pyd（未加壳，可直接 import）。
不写任何游戏文件。
"""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))          # 游戏根
sys.path.insert(0, os.path.join(ROOT, 'runtime'))

import native_cpk as nc  # noqa: E402

NEW_CPK = os.path.join(ROOT, 'game', 'cpk', 'dt200_console_all.cpk')
ORIG_CPK = os.path.join(ROOT, 'data', 'studio', 'pc-native', 'originals', 'dt200_console_all.cpk')
PESDB = 'common/etc/pesdb/'
REC = 400


def load(path):
    with open(path, 'rb') as fh:
        return nc.Cpk(fh.read())


def plain(cpk, name):
    return nc.unwrap(cpk.read(name))


def player_ids(raw):
    return [struct.unpack('<Q', raw[i * REC + 8:i * REC + 16])[0] for i in range(len(raw) // REC)]


def main():
    g, o = load(NEW_CPK), load(ORIG_CPK)
    print('cpk entries  new=%d  orig=%d  (+%d)' % (len(g.files), len(o.files), len(g.files) - len(o.files)))

    table = {'Player.bin': None, 'PlayerVariationDetail.bin': None,
             'PlayerBooster.bin': None, 'PlayerSkill.bin': None}
    for name in table:
        a, b = plain(o, PESDB + name), plain(g, PESDB + name)
        table[name] = (a, b)
        print('%-32s %8d -> %8d  (%+d)' % (name, len(a), len(b), len(b) - len(a)))

    a, b = table['Player.bin']
    print('Player.bin records  %d -> %d  (+%d)  stride=%d' % (len(a) // REC, len(b) // REC, (len(b) - len(a)) // REC, REC))
    ids = player_ids(b)
    print('  升序排列 =', ids == sorted(ids))
    ws = [c for c in ids if ((c >> 28) & 0xFFF) >= 4000]
    print('  agent>=4000 的工坊卡条数 =', len(ws))

    if len(ws) >= 1:
        cid = ws[0]
        i = ids.index(cid)
        r = b[i * REC:(i + 1) * REC]
        print('  样本卡号', cid, '序号', i)
        print('   +0 version', struct.unpack('<I', r[0:4])[0])
        for pat in (b'\x00',):
            pass
        print('   +8 卡号', struct.unpack('<Q', r[8:16])[0])
        print('   名字字段偏移（ASCII 非零段）:', end=' ')
        seg, j = [], 88
        while j < REC:
            while j < REC and r[j] == 0:
                j += 1
            s = j
            while j < REC and r[j] != 0:
                j += 1
            if j > s:
                seg.append((s, r[s:j].decode('ascii', 'replace')))
        print(seg)

    # 换算表
    csv_a = plain(o, 'common/etc/playercard/filenameConvTable.csv').decode('utf-8-sig', 'replace').splitlines()
    csv_b = plain(g, 'common/etc/playercard/filenameConvTable.csv').decode('utf-8-sig', 'replace').splitlines()
    set_a = set(csv_a)
    added = [line for line in csv_b if line not in set_a]
    print('filenameConvTable.csv 行数 %d -> %d  (新增 %d)' % (len(csv_a), len(csv_b), len(added)))

    # 回归自检：两个实验卡号必须不在表里
    for tid in (90155121687423, 90155121687424):
        vd = table['PlayerVariationDetail.bin'][1]
        print('实验卡号 %d: Player.bin=%s  VD=%s' % (
            tid, tid in ids, vd.find(struct.pack('<Q', tid)) >= 0))


if __name__ == '__main__':
    main()
