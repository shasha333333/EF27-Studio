# -*- coding: utf-8 -*-
"""本地 cpk 改动组件：重放 / 查看 / 分发。

常用：
    python -B work\\ef27-local-mods\\reapply.py                  # 需要就重放（已应用 0.1 秒跳过）
    python -B work\\ef27-local-mods\\reapply.py --status         # 组件清单 + 四份一致性
    python -B work\\ef27-local-mods\\reapply.py --dry-run        # 只看会改什么
    python -B work\\ef27-local-mods\\reapply.py --list           # 列组件
    python -B work\\ef27-local-mods\\reapply.py --rebuild        # 从基线快照重放（停用组件后用）

分发：
    python -B work\\ef27-local-mods\\reapply.py --export coach-booster-944
    python -B work\\ef27-local-mods\\reapply.py --install <组件 json 或解压后的 component.json>

兜底：
    python -B work\\ef27-local-mods\\reapply.py --list-backups
    python -B work\\ef27-local-mods\\reapply.py --restore [备份路径]
"""
import argparse
import json
import os
import sys
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import local_mods as lm  # noqa: E402


def _print_status(st):
    comps = lm.load_components()
    print('live 包      : %s' % st['live_cpk'])
    print('盘上哈希     : %s' % st['sha256'])
    print('登记哈希     : %s' % st['recorded'])
    c = st['copies']
    print('副本一致     : %s  (download=%s release=%s)' % (
        c['consistent'], (c['download'] or '-')[:12], (c['release'] or '-')[:12]))
    print('基线快照     : %s' % (st['base'].get('sha256') or '（还没有，第一次重放时自动留）'))
    print('已应用(状态) : %s' % st['state'].get('applied_sha256'))
    print('组件摘要     : %s' % st['components_digest'])
    print('状态         : %s' % ('已是最新，启动时秒过' if st['up_to_date'] else '需要重放'))
    print('游戏在跑     : %s' % st['game_running'])
    print('包备份       : %d 份' % len(st['backups']))
    print('组件         :')
    for cid, title, lines in lm.describe_components(comps):
        flag = 'on ' if next((c for c in comps if c['id'] == cid), {}).get('enabled', True) else 'off'
        print('  [%s] %s  — %s' % (flag, cid, title))
        for line in lines:
            print('        ' + line)
    if not comps:
        print('  （components\\ 里没有组件）')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true', help='只打印计划，不写盘')
    ap.add_argument('--status', action='store_true', help='状态 + 组件清单')
    ap.add_argument('--force', action='store_true', help='忽略状态文件，强制重放')
    ap.add_argument('--rebuild', action='store_true', help='从基线快照重放（停用组件后用）')
    ap.add_argument('--no-save-backup', action='store_true', help='不做存档备份')
    ap.add_argument('--list', action='store_true', help='列出组件 id')
    ap.add_argument('--export', metavar='ID', help='把单个组件打成可分发 zip')
    ap.add_argument('--out', metavar='DIR', help='--export 的输出目录（默认 _data\\dist）')
    ap.add_argument('--install', metavar='JSON', help='安装组件 json 并立即应用')
    ap.add_argument('--list-backups', action='store_true', help='列出包备份')
    ap.add_argument('--restore', nargs='?', const='', metavar='BAK',
                    help='恢复备份并同步登记（不带路径=最近一份）')
    ap.add_argument('--json', action='store_true', help='结果以 JSON 输出')
    args = ap.parse_args()

    try:
        if args.list:
            comps = lm.load_components()
            for c in comps:
                print('%-28s v%-3s %-10s %s  %s' % (
                    c['id'], c.get('version', 1), c.get('kind') or 'cpk-native',
                    'on ' if c.get('enabled', True) else 'off', c.get('title') or ''))
            if not comps:
                print('（components\\ 里没有组件）')
            return 0

        if args.export:
            path = lm.export_component(args.export, args.out)
            print('[local-mods] 已导出：%s' % os.path.relpath(path, lm.ROOT))
            print('  解压到游戏的 work\\ 下，双击里面的 安装.cmd 即可。')
            return 0

        if args.install:
            res = lm.install_component(args.install)
            print('[local-mods] 已安装并应用：%s -> %s' % (
                res.get('installed_to'), (res.get('sha256') or '')[:12]))
            for line in res.get('changes') or []:
                print('  - ' + line)
            return 0

        if args.list_backups:
            files = lm.list_backups()
            for p in files:
                print(os.path.relpath(p, lm.ROOT))
            if not files:
                print('（_data\\backups\\local-mods 里还没有包备份）')
            return 0

        if args.restore is not None:
            res = lm.restore(args.restore or None)
            if args.json:
                print(json.dumps(res, ensure_ascii=False, indent=2))
            else:
                print('[local-mods] 已恢复：%s' % res['from'])
                print('  哈希 %s（三份副本 + 登记已同步）' % res['sha256'][:16])
                print('  恢复前的包另存为 %s' % res['previous_backed_up'])
            return 0

        if args.status:
            st = lm.status()
            if args.json:
                print(json.dumps(st, ensure_ascii=False, indent=2))
            else:
                _print_status(st)
            return 0

        res = lm.apply(dry_run=args.dry_run, force=args.force, rebuild=args.rebuild,
                       backup_save=not args.no_save_backup)
        if args.json:
            print(json.dumps(res, ensure_ascii=False, indent=2))
            return 0

        kind = res.get('status')
        if kind == 'up-to-date':
            print('[local-mods] 已是最新，跳过（%s %s）' % (res['live_cpk'], res['sha256'][:12]))
            return 0
        if kind == 'dry-run':
            print('[local-mods] DRY RUN：%s  盘上 %s -> 目标 %s' % (
                res['live_cpk'], res['sha256'][:12], res['target_sha256'][:12]))
            for line in res['changes'] or ['（无需改动）']:
                print('  - ' + line)
            return 0

        print('[local-mods] 已重放并发布：%s' % res['live_cpk'])
        for line in res['changes'] or ['（组件与现状一致）']:
            print('  - ' + line)
        print('  哈希 %s -> %s' % ((res.get('previous') or '')[:12], res['sha256'][:12]))
        if res.get('base_note'):
            print('  基线快照已%s' % ('更新' if res['base_note'] == 'updated' else '保存'))
        if res.get('backup'):
            print('  包备份 %s' % res['backup'])
        if res.get('save_backup'):
            print('  存档备份 %s' % res['save_backup'])
        if res.get('save_restored_from'):
            print('  ⚠ 存档丢失，已从 %s 恢复' % res['save_restored_from'])
        return 0
    except Exception as exc:  # noqa: BLE001
        print('[local-mods] 失败：%s' % exc)
        if os.environ.get('EF27_LOCAL_MODS_DEBUG'):
            traceback.print_exc()
        return 1


if __name__ == '__main__':
    sys.exit(main())
