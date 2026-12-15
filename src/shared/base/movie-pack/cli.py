# -*- coding: utf-8 -*-
"""ef27 动态背景（影片）CLI —— 薄壳；逻辑全在 `movielib.py`（卡面重绘 GUI 也调那份）。

    python work\\ef27-movie-pack\\cli.py periods [--design 0500]
    python work\\ef27-movie-pack\\cli.py info 0500/316
    python work\\ef27-movie-pack\\cli.py extract 0500/316 [-o x.usm]
    python work\\ef27-movie-pack\\cli.py build 0500/316 新片.usm [--name X] [--out 目录]
    python work\\ef27-movie-pack\\cli.py install 某.pak
    python work\\ef27-movie-pack\\cli.py apply 0500/316 新片.usm        # build + install
    python work\\ef27-movie-pack\\cli.py status [--scan]
    python work\\ef27-movie-pack\\cli.py uninstall 名字 | --all

TARGET 三种写法都认：14 位卡号 / `0500/316` / `0500_316`。
**换 USM 只改 f02（主体动效）**：f05（辅助动效）、f10（卡面流光）都不动，写了 `_f05`/`_f10` 也会落成 f02。
"""
import argparse
import os
import re
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import movielib as ml


def cmd_periods(args):
    rows = {}
    for info in ml.all_paks():
        for n in info['names']:
            m = re.fullmatch(r'([0-9a-f]{4})_(\d+)_(f\d\d)_v\.usm', n)
            if not m:
                continue
            d, per, slot = m.group(1), int(m.group(2)), m.group(3)
            if args.design and d != args.design.lower():
                continue
            rows.setdefault((d, per), []).append((slot, Path(info['path']).name))
    if not rows:
        print('（没有匹配的影片）')
        return 0
    print('%-6s %-6s %-10s %s' % ('设计', '期次', '槽位', '所在包'))
    for (d, per), items in sorted(rows.items()):
        print('%-6s %-6d %-10s %s' % (d, per, ','.join(sorted({s for s, _ in items})),
                                      ','.join(sorted({p for _, p in items}))))
    print('\n共 %d 个 (设计,期次)。用 `info <设计/期次>` 看某一期影响多少张卡。' % len(rows))
    return 0


def cmd_info(args):
    r = ml.resolve(args.target)
    print('目标      : %s/%s  槽位 %s（写法 %s）' % (r['design'], r['period'], r['slot'], args.target))
    print('影片层名  : %s' % r['layer'])
    if r['alias']:
        print('别名换算  : %s → %s（anim-map.csv 命中）' % (r['layer'], r['alias']))
    else:
        print('别名换算  : 无（直接用层名）')
    hits = ml.find_movie(r['real_layer'])
    if not hits:
        print('基础包    : ✗ 没找到 %s（可能这一期本来就没有动效）' % ml.movie_file(r['real_layer']))
    for h in hits:
        print('基础包    : ✓ %s  mount=%r  seed=0x%08x'
              % (Path(h['path']).name, h['mount'], h['seed']))
    cache = ml.ANIM_CACHE / (r['real_layer'] + '_v')
    if cache.exists():
        print('原片缓存  : %s' % cache)
    rows = ml.affected(r['design'], r['period'])
    print('影响范围  : 这一期你队里共 %d 张' % len(rows))
    for pid, name in rows[:12]:
        print('            %-15d %s' % (pid, name or '(payload 无名字)'))
    if len(rows) > 12:
        print('            … 另有 %d 张' % (len(rows) - 12))
    for s in ml.status():
        if ml.movie_file(r['real_layer']) in s['movies']:
            print('已装包    : %s（覆盖中就生效）' % s['name'])
    return 0


def cmd_extract(args):
    got = ml.extract(args.target, args.out)
    print('✓ %d B  %s  (%s)' % (got['size'], got['path'], got['source']))
    return 0


def _build(args):
    got = ml.build_pak(args.target, args.usm, args.name, args.out)
    print('✓ 出包 %s  %d B  资源=%s  mount=%r  自检=OK'
          % (got['pak'], got['size'], ml.movie_file(got['layer']), got['mount']))
    return got


def _install(pak):
    try:
        dst = ml.install(pak)
    except OSError as e:
        print('✗ 写不进 ~mods（游戏还开着？）：%s' % e)
        print('  手动放：%s' % pak)
        return 1
    print('✓ 已装 %s' % dst)
    print('  回滚：删这一个文件，或 `cli.py uninstall --all`')
    print('  验证（不用进游戏）：`cli.py status --scan`')
    return 0


def cmd_build(args):
    got = _build(args)
    print('下一步：`install %s`（游戏需完全退出）' % got['pak'])
    return 0


def cmd_install(args):
    return _install(args.pak)


def cmd_apply(args):
    got = _build(args)
    return _install(got['pak'])


def cmd_movies(args):
    items = ml.catalog()
    if getattr(args, 'slot', None) and args.slot not in ('', '全部'):
        items = [e for e in items if (ml.slot_of(e['name']) or '其它') == args.slot]
    if args.grep:
        kw = args.grep.lower()
        items = [e for e in items if kw in e['name'].lower() or kw in e['where'].lower()]
    if args.official_only:
        items = [e for e in items if e['official']]
    if args.mods_only:
        items = [e for e in items if not e['official']]
    for e in items:
        flag = '  ← 已被 ~mods 覆盖' if e['overridden'] else ''
        print('  [%s] %-24s %s%s' % (e['tag'], e['name'], e['where'], flag))
    print('\n共 %d 支。`fetch <名字>` 取到本地（默认 _data\\movies\\），取到就能在 GUI/`apply` 里用。'
          % len(items))
    return 0


def cmd_fetch(args):
    got = ml.fetch(args.name, args.out)
    print('✓ %d B  %s  (%s)' % (got['size'], got['path'], got['source']))
    print('下一步：`apply <期次> %s`，或在卡面重绘 GUI 里「选 USM…」指向它。' % got['path'])
    return 0


def cmd_status(args):
    items = ml.status()
    if not items:
        print('~mods 里没有影片包（干净状态）')
        return 0
    print('~mods 里的影片包 %d 个：' % len(items))
    for s in items:
        tag = '本工具' if s['ours'] else '作者/其它'
        print('  %-30s %3d 条影片  [%s]  mount=%r'
              % (s['name'], len(s['movies']), tag, s['mount']))
        for n in s['movies'][:6]:
            line = '      ' + n
            if args.scan:
                c = ml.cue_scan(n)
                if isinstance(c, int):
                    line += '    cue4parse 命中 %d%s' % (c, '（已挂载）' if c > 1 else '（未挂载/仅基线）')
                else:
                    line += '    cue4parse 扫描失败'
            print(line)
    return 0


def cmd_uninstall(args):
    if args.all:
        killed = ml.uninstall_all()
        if not killed:
            print('没有本工具打的影片包（作者的影片包不会被碰）')
            return 0
        for p in killed:
            print('  ✗ 删除 %s' % p.name)
        print('✓ 恢复原状（%d 个）' % len(killed))
        return 0
    if not args.target:
        print('✗ 给包名，或 --all 删掉本工具打的影片包')
        return 1
    p = ml.uninstall_one(args.target)
    print('✓ 已删除 %s（游戏里那一期回到原动效）' % p)
    return 0


def main():
    ap = argparse.ArgumentParser(prog='cli.py', description='ef27 动态背景（影片）工具')
    sub = ap.add_subparsers(dest='cmd', required=True)

    p = sub.add_parser('periods', help='列出基础包里现成的影片期次')
    p.add_argument('--design', help='只看某个设计码，如 0500')
    p.set_defaults(fn=cmd_periods)

    p = sub.add_parser('info', help='解析某一期用哪段影片、影响哪些卡')
    p.add_argument('target')
    p.set_defaults(fn=cmd_info)

    p = sub.add_parser('extract', help='取原片（压缩条目回落历史缓存）')
    p.add_argument('target')
    p.add_argument('-o', '--out')
    p.set_defaults(fn=cmd_extract)

    p = sub.add_parser('build', help='出一片影片 pak')
    p.add_argument('target')
    p.add_argument('usm')
    p.add_argument('--name')
    p.add_argument('--out')
    p.set_defaults(fn=cmd_build)

    p = sub.add_parser('install', help='把 pak 装进 ~mods')
    p.add_argument('pak')
    p.set_defaults(fn=cmd_install)

    p = sub.add_parser('apply', help='build + install')
    p.add_argument('target')
    p.add_argument('usm')
    p.add_argument('--name')
    p.add_argument('--out')
    p.set_defaults(fn=cmd_apply)

    p = sub.add_parser('movies', help='列出游戏/工坊里已有的所有 USM（影片库）')
    p.add_argument('--grep', help='按名字/所在包过滤')
    p.add_argument('--slot', help='按槽位过滤：f02 / f05 / f10 / b08 / m06 / 其它')
    p.add_argument('--official-only', action='store_true')
    p.add_argument('--mods-only', action='store_true')
    p.set_defaults(fn=cmd_movies)

    p = sub.add_parser('fetch', help='把库里某一支取到本地')
    p.add_argument('name')
    p.add_argument('-o', '--out')
    p.set_defaults(fn=cmd_fetch)

    p = sub.add_parser('status', help='看 ~mods 里的影片包（--scan 验挂载）')
    p.add_argument('--scan', action='store_true')
    p.set_defaults(fn=cmd_status)

    p = sub.add_parser('uninstall', help='删影片包（回滚）')
    p.add_argument('target', nargs='?')
    p.add_argument('--all', action='store_true', help='删掉本工具打的全部影片包')
    p.set_defaults(fn=cmd_uninstall)

    args = ap.parse_args()
    try:
        return args.fn(args)
    except ml.MovieError as e:
        print('✗ %s' % e)
        return 1


if __name__ == '__main__':
    sys.exit(main())
