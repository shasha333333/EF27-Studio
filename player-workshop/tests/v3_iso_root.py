# -*- coding: utf-8 -*-
"""V3 迁移：工坊隔离游戏根（只读 live 来源，写只进隔离目录）。

用法（在 live 工作区执行）：
    python -B work\\ef27-player-workshop\\tests\\v3_iso_root.py init [--name NAME]

产物：work\\ef27-player-workshop\\cache\\isolation\\<name>\\
  root\\game\\cpk\\dt870_console_win.cpk
  root\\game\\ProgramData\\...\\Download\\dt870_console_win.cpk
  root\\data\\gateway\\my-team.sqlite3、pc-installed.json
  root\\data\\studio\\pc-native\\releases\\<release>\\manifest.json
  root\\runtime\\native_cpk.pyd
  root\\work\\ef27-base\\{libs,mod-pack,bin\\retoc,card-render}
  root\\work\\ef27-player-workshop\\app\\...
  env.json、baseline.json

用非模拟模式跑隔离根：EF27_CARD_LAB_ROOT=root、EF27_GAME_ROOT=root，
代码从 root\\work\\ef27-player-workshop\\app\\lab\\cli.py 启动；
不要设置 EF27_CARD_LAB_SIMULATION。
"""
import argparse
import hashlib
import json
import os
import shutil
import sqlite3
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJ = HERE.parent
LIVE_ROOT = PROJ.parent.parent
ISO_BASE = PROJ / 'cache' / 'isolation'
KEEP_APP = True


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def copy_file(src, dst):
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)


def copy_tree(src, dst):
    if dst.exists():
        raise RuntimeError('目标已存在，拒绝覆盖：%s' % dst)
    shutil.copytree(src, dst)


def sqlite_backup(src, dst):
    dst.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(src))
    try:
        out = sqlite3.connect(str(dst))
        try:
            con.backup(out)
        finally:
            out.close()
    finally:
        con.close()


def snapshot():
    installed = json.loads((LIVE_ROOT / 'data' / 'gateway' / 'pc-installed.json')
                           .read_text('utf-8'))
    rel = installed['release']
    rel_dir = LIVE_ROOT / rel.replace('\\', '/')
    save = LIVE_ROOT / 'data' / 'gateway' / 'my-team.sqlite3'
    cpk = LIVE_ROOT / 'game' / 'cpk' / 'dt870_console_win.cpk'
    dl = LIVE_ROOT / 'game' / 'ProgramData' / 'KONAMI' / 'eFootball' / 'ST' / \
        'Download' / 'dt870_console_win.cpk'
    comps = LIVE_ROOT / 'work' / 'ef27-player-workshop' / 'app' / 'data' / 'components'
    return {
        'cpk': sha256(cpk), 'download': sha256(dl), 'save': sha256(save),
        'installed': sha256(LIVE_ROOT / 'data' / 'gateway' / 'pc-installed.json'),
        'release_manifest': sha256(rel_dir / 'manifest.json'),
        'release_cpk': sha256(rel_dir / 'dt870_console_win.cpk') if (rel_dir / 'dt870_console_win.cpk').is_file() else None,
        'components': sorted(p.name for p in comps.glob('*.json')),
        'agents': sha256(LIVE_ROOT / 'work' / 'ef27-player-workshop' / 'app' / 'data' / 'lab' / 'agents.json'),
        'backups_dir_exists': (LIVE_ROOT / 'work' / 'ef27-player-workshop' / 'cache' / 'backups').is_dir(),
    }


def init(base):
    if base.exists():
        raise SystemExit('隔离目录已存在：%s（不覆盖，换个 --name）' % base)
    root = base / 'root'
    live = LIVE_ROOT
    installed_path = live / 'data' / 'gateway' / 'pc-installed.json'
    installed = json.loads(installed_path.read_text('utf-8'))
    rel = installed['release'].replace('\\', '/')
    rel_dir = live / rel

    # 游戏根基础文件
    copy_file(live / 'game' / 'cpk' / 'dt870_console_win.cpk',
              root / 'game' / 'cpk' / 'dt870_console_win.cpk')
    copy_file(live / 'game' / 'ProgramData' / 'KONAMI' / 'eFootball' / 'ST' /
              'Download' / 'dt870_console_win.cpk',
              root / 'game' / 'ProgramData' / 'KONAMI' / 'eFootball' / 'ST' /
              'Download' / 'dt870_console_win.cpk')
    sqlite_backup(live / 'data' / 'gateway' / 'my-team.sqlite3',
                  root / 'data' / 'gateway' / 'my-team.sqlite3')
    copy_file(installed_path, root / 'data' / 'gateway' / 'pc-installed.json')
    # release：只带 manifest（dt870 留给 publish 生成，便于验证发布）
    copy_file(rel_dir / 'manifest.json', root / rel / 'manifest.json')
    copy_file(live / 'runtime' / 'native_cpk.pyd', root / 'runtime' / 'native_cpk.pyd')
    copy_tree(live / 'studio' / 'pc-resources', root / 'studio' / 'pc-resources')

    # 底座副本（只复制工坊会用到的）
    base_src = live / 'work' / 'ef27-base'
    for rel_base in ('libs', 'mod-pack', 'bin/retoc'):
        src = base_src / Path(*rel_base.split('/'))
        if src.is_dir():
            copy_tree(src, root / 'work' / 'ef27-base' / Path(*rel_base.split('/')))
        elif src.is_file():
            copy_file(src, root / 'work' / 'ef27-base' / Path(*rel_base.split('/')))

    # 工坊代码 + 持久数据副本
    app_src = live / 'work' / 'ef27-player-workshop' / 'app'
    copy_tree(app_src, root / 'work' / 'ef27-player-workshop' / 'app')
    for item in (live / 'work' / 'ef27-player-workshop').iterdir():
        if item.is_file():
            copy_file(item, root / 'work' / 'ef27-player-workshop' / item.name)

    base.mkdir(parents=True, exist_ok=True)
    env_doc = {
        'root': str(root),
        'cli': str(root / 'work' / 'ef27-player-workshop' / 'app' / 'lab' / 'cli.py'),
        'note': 'EF27_CARD_LAB_ROOT=root, EF27_GAME_ROOT=root; 不设 EF27_CARD_LAB_SIMULATION',
    }
    (base / 'env.json').write_text(
        json.dumps(env_doc, ensure_ascii=False, indent=2) + '\n', 'utf-8')
    live_snap = snapshot()
    (base / 'baseline.json').write_text(
        json.dumps({'live': live_snap, 'sim': {
            'cpk': sha256(root / 'game' / 'cpk' / 'dt870_console_win.cpk'),
            'save': sha256(root / 'data' / 'gateway' / 'my-team.sqlite3'),
            'installed': sha256(root / 'data' / 'gateway' / 'pc-installed.json'),
            'release_manifest': sha256(root / rel / 'manifest.json'),
        }}, ensure_ascii=False, indent=2) + '\n', 'utf-8')
    print('BASE=%s' % base)
    print('ROOT=%s' % root)
    print('CLI=%s' % env_doc['cli'])
    print('LIVE_SNAP=%s' % json.dumps(live_snap, ensure_ascii=False))


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('init')
    p.add_argument('--name', default=time.strftime('v3-%Y%m%d-%H%M%S'))
    args = ap.parse_args()
    if args.cmd == 'init':
        init(ISO_BASE / args.name)


if __name__ == '__main__':
    main()
