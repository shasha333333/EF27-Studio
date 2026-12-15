# -*- coding: utf-8 -*-
r"""给一张个人球员卡补 filenameConvTable.csv 的卡面映射行（8 行之 7，共享行跳过）。

对照真实工坊卡（如 89059640427848）的行集合，把卡号换成目标卡号后追加：
    0500_<agent>_f07_<id>_,<id>f
    0500_<agent>_f09_<id>_,pcw_design_empty_v1
    0500_f07_<id>_,<id>f
    0500_f09_<id>_,pcw_design_empty_v1
    <id>_,<id>_
    <id>_l,<id>_l
    <id>f,<id>f
其中 `0500_<agent>_f07,<id>f` 是所有卡共享的一行，已存在就不动。

用法：
    .\python\python.exe -B work\ef27-workshop-pesdb\add_conv_rows.py --card 89055610056649 --agent 4078
    ...加 --apply 才写盘（先整文件备份 dt200）
"""
import argparse
import os
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'runtime'))

import native_cpk as nc  # noqa: E402

CPK = os.path.join(ROOT, 'game', 'cpk', 'dt200_console_all.cpk')
BACKUPS = os.path.join(ROOT, '_data', 'backups')
CSV = 'common/etc/playercard/filenameConvTable.csv'


def rows_for(cid, agent, style='0500'):
    c = str(cid)
    return [
        '%s_%s_f07_%s_,%sf' % (style, agent, c, c),
        '%s_%s_f09_%s_,pcw_design_empty_v1' % (style, agent, c),
        '%s_f07_%s_,%sf' % (style, c, c),
        '%s_f09_%s_,pcw_design_empty_v1' % (style, c),
        '%s_,%s_' % (c, c),
        '%s_l,%s_l' % (c, c),
        '%sf,%sf' % (c, c),
    ]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--card', type=int, default=89055610056649)
    ap.add_argument('--agent', type=int, default=4078)
    ap.add_argument('--cpk', default=CPK, help='目标 cpk（默认 dt200）')
    ap.add_argument('--apply', action='store_true')
    args = ap.parse_args()
    cpk_path = args.cpk

    c = nc.Cpk(open(cpk_path, 'rb').read())
    print('target cpk  %s' % cpk_path)
    blob = c.read(CSV)
    text = nc.unwrap(blob).decode('utf-8-sig')
    lines = text.splitlines()
    have = set(lines)
    add = [r for r in rows_for(args.card, args.agent) if r not in have]
    print('csv lines %d -> %d  (+%d)' % (len(lines), len(lines) + len(add), len(add)))
    for r in add:
        print('   +', r)
    if not add:
        raise SystemExit('没有要加的行')
    if args.apply is False:
        print('DRY RUN — 没有写盘。加 --apply 才写。')
        return

    new_text = text if text.endswith('\n') else text + '\n'
    new_text += '\n'.join(add) + '\n'
    plain = new_text.encode('utf-8')
    new_blob = nc.wrap(plain, blob)
    if nc.unwrap(new_blob) != plain:
        raise SystemExit('wrap/unwrap 往返不一致，放弃')
    out = c.replace({CSV: new_blob})

    c2 = nc.Cpk(out)
    diff = [k for k in c.files if c.read(k) != c2.read(k)]
    if diff != [CSV]:
        raise SystemExit('自检失败：改动了 %r' % diff)
    back = nc.unwrap(c2.read(CSV)).decode('utf-8-sig').splitlines()
    assert all(r in set(back) for r in add), '自检失败：回读缺行'
    print('self-check   OK  csv lines=%d  cpk %d -> %d' % (len(back), len(c.raw), len(out)))

    os.makedirs(BACKUPS, exist_ok=True)
    stamp = time.strftime('%Y%m%d-%H%M%S')
    bak = os.path.join(BACKUPS, os.path.basename(cpk_path) + '.%s.bak' % stamp)
    shutil.copy2(cpk_path, bak)
    tmp = cpk_path + '.new'
    with open(tmp, 'wb') as fh:
        fh.write(out)
    shutil.move(tmp, cpk_path)
    print('backup       %s' % os.path.relpath(bak, ROOT))
    print('written      %d bytes' % os.path.getsize(cpk_path))
    print('rollback     Copy-Item "%s" "%s" -Force' % (bak, cpk_path))


if __name__ == '__main__':
    main()
