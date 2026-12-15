# -*- coding: utf-8 -*-
"""V3 迁移：工坊隔离现场（只读 live 来源，写只进隔离目录）。

用法（在 EF27-Studio\\player-workshop 下）：
    python -B tests\\v3_iso_root.py init [--name NAME]

产物：player-workshop\\cache\\isolation\\<name>\\
  studio\\base\\{libs,mod-pack,bin\\retoc,card-render,tool-paths.json}
  studio\\player-workshop\\app\\...
  root\\game\\cpk\\dt870_console_win.cpk
  root\\game\\ProgramData\\...\\Download\\dt870_console_win.cpk
  root\\data\\gateway\\my-team.sqlite3、pc-installed.json
  root\\data\\studio\\pc-native\\releases\\<release>\\manifest.json
  root\\runtime\\native_cpk.pyd
  root\\studio\\pc-resources
  env.json、baseline.json

用非模拟模式跑隔离现场：EF27_CARD_LAB_ROOT=root、EF27_GAME_ROOT=root，
代码从 studio\\player-workshop\\app\\lab\\cli.py 启动；不要设置 EF27_CARD_LAB_SIMULATION。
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
PROJ = HERE.parent                       # player-workshop
LIVE_STUDIO = PROJ.parents[2]            # EF27-Studio
ISO_BASE = PROJ / 'cache' / 'isolation'
KEEP_APP = True


def _live_game_root():
    for hint in (PROJ / 'app' / 'root-path.txt', LIVE_STUDIO / 'root-path.txt'):
        try:
            raw = hint.read_text(encoding='utf-8').strip().strip('"')
        except OSError:
            continue
        if raw and (Path(raw) / 'data' / 'gateway' / 'my-team.sqlite3').is_file():
            return Path(raw)
    env = (os.environ.get('EF27_GAME_ROOT') or '').strip().strip('"')
    if env and (Path(env) / 'data' / 'gateway' / 'my-team.sqlite3').is_file():
        return Path(env)
    raise SystemExit('找不到 live 游戏根目录：设置 EF27_GAME_ROOT 或在 EF27-Studio\\root-path.txt 写入游戏根')


LIVE_GAME = _live_game_root()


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
    live = LIVE_GAME
    installed = json.loads((live / 'data' / 'gateway' / 'pc-installed.json')
                           .read_text('utf-8'))
    rel = installed['release']
    rel_dir = live / rel.replace('\\', '/')
    save = live / 'data' / 'gateway' / 'my-team.sqlite3'
    cpk = live / 'game' / 'cpk' / 'dt870_console_win.cpk'
    dl = live / 'game' / 'ProgramData' / 'KONAMI' / 'eFootball' / 'ST' / \
        'Download' / 'dt870_console_win.cpk'
    comps = PROJ / 'app' / 'data' / 'components'
    return {
        'cpk': sha256(cpk), 'download': sha256(dl), 'save': sha256(save),
        'installed': sha256(live / 'data' / 'gateway' / 'pc-installed.json'),
        'release_manifest': sha256(rel_dir / 'manifest.json'),
        'release_cpk': sha256(rel_dir / 'dt870_console_win.cpk') if (rel_dir / 'dt870_console_win.cpk').is_file() else None,
        'components': sorted(p.name for p in comps.glob('*.json')),
        'agents': sha256(PROJ / 'app' / 'data' / 'lab' / 'agents.json'),
        'backups_dir_exists': (PROJ / 'cache' / 'backups').is_dir(),
    }


def init(base):
    if base.exists():
        raise SystemExit('隔离目录已存在：%s（不覆盖，换个 --name）' % base)
    root = base / 'root'          # 隔离的游戏根
    studio = base / 'studio'      # 隔离的 EF27-Studio（共享底座 + 工坊代码）
    live = LIVE_GAME
    live_studio = LIVE_STUDIO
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
    base_src = live_studio / 'src' / 'shared' / 'base'
    for rel_base in ('libs', 'mod-pack', 'bin/retoc', 'card-render'):
        src = base_src / Path(*rel_base.split('/'))
        if src.is_dir():
            copy_tree(src, studio / 'src' / 'shared' / 'base' / Path(*rel_base.split('/')))
        elif src.is_file():
            copy_file(src, studio / 'src' / 'shared' / 'base' / Path(*rel_base.split('/')))
    for name in ('tool-paths.json',):
        if (base_src / name).is_file():
            copy_file(base_src / name, studio / 'src' / 'shared' / 'base' / name)

    # 工坊代码 + 持久数据副本
    app_src = live_studio / 'src' / 'tools' / 'player-workshop' / 'app'
    copy_tree(app_src, studio / 'src' / 'tools' / 'player-workshop' / 'app')
    for item in (live_studio / 'src' / 'tools' / 'player-workshop').iterdir():
        if item.is_file() and item.name != 'root-path.txt':
            copy_file(item, studio / 'src' / 'tools' / 'player-workshop' / item.name)
    # 隔离现场自己的 root-path（避免回指 live）
    (studio / 'root-path.txt').write_text(str(root), encoding='utf-8')
    (studio / 'src' / 'tools' / 'player-workshop' / 'app' / 'root-path.txt').write_text(str(root), encoding='utf-8')

    base.mkdir(parents=True, exist_ok=True)
    env_doc = {
        'root': str(root),
        'studio': str(studio),
        'cli': str(studio / 'src' / 'tools' / 'player-workshop' / 'app' / 'lab' / 'cli.py'),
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
    print('STUDIO=%s' % studio)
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
