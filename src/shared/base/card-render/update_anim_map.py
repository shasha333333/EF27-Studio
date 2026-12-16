# -*- coding: utf-8 -*-
"""更新内置回退表 `cardrender\\anim-map.csv`（使用 base 的统一 CPK 提取逻辑）。

数据来源：dt200 基础包 + Download 下按文件名排序的 dt*.cpk 中的
`common/etc/playercard/filenameConvTable.csv`，后者覆盖前者。
内置回退表人工维护，排除本机 CPK 里的定制映射；运行时表仍会包含定制映射。
"""
import argparse
import csv
import os
import shutil
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
STUDIO = HERE.parents[3]
TARGET = HERE / 'cardrender' / 'anim-map.csv'
FALLBACK_EXCLUDE = {'0601_2030_f02', '0601_2030_f02_v'}


def _game_root():
    env = os.environ.get('EF27_GAME_ROOT')
    if env:
        return Path(env)
    try:
        raw = (STUDIO / 'root-path.txt').read_text(encoding='utf-8').strip().strip('"')
    except OSError:
        raw = ''
    if raw:
        return Path(raw)
    raise RuntimeError('找不到游戏根目录：设置 EF27_GAME_ROOT 或在 EF27-Studio\\root-path.txt 写入游戏根')


ROOT = _game_root()
sys.path.insert(0, str(HERE / 'cardrender'))
import runtime_map  # noqa: E402


def _read_old(path):
    if not path.is_file():
        return {}
    with open(path, encoding='utf-8-sig') as fh:
        return runtime_map._parse_rows(fh.read())


def main():
    ap = argparse.ArgumentParser(description='更新内置 anim-map.csv 回退表（运行时表由 cardrender 自动提取）')
    ap.add_argument('--dry-run', action='store_true')
    args = ap.parse_args()

    merged = runtime_map.extract_rows(ROOT)
    for key in FALLBACK_EXCLUDE:
        merged.pop(key, None)
    print('CPK 来源：%s' % ', '.join(p.name for _tag, p in runtime_map.source_files(ROOT)))
    old = _read_old(TARGET)
    new_only = {k: v for k, v in merged.items() if k not in old}
    changed = {k: (old[k], merged[k]) for k in old if k in merged and old[k] != merged[k]}
    gone = [k for k in old if k not in merged]
    print('现用 %d 行 → 合并后 %d 行（新增 %d / 改值 %d / 消失 %d）'
          % (len(old), len(merged), len(new_only), len(changed), len(gone)))
    for k, v in list(new_only.items())[:20]:
        print('  + %-18s -> %s' % (k, v))
    for k, (a, b) in list(changed.items())[:10]:
        print('  ~ %-18s %s -> %s' % (k, a, b))
    if args.dry_run:
        print('（--dry-run：没写盘）')
        return 0
    if not new_only and not changed and not gone:
        print('没有变化，不写盘')
        return 0
    bak = TARGET.with_name('anim-map.csv.bak-%s' % time.strftime('%Y%m%d'))
    if TARGET.is_file() and not bak.exists():
        shutil.copy2(TARGET, bak)
        print('备份 ->', bak.name)
    bom = TARGET.is_file() and TARGET.read_bytes()[:3] == b'\xef\xbb\xbf'
    with open(TARGET, 'w', encoding='utf-8-sig' if bom else 'utf-8', newline='') as fh:
        w = csv.writer(fh)
        w.writerow(['before', 'after'])
        for k in sorted(merged):
            w.writerow([k, merged[k]])
    print('写入 %s（%d B）' % (TARGET, TARGET.stat().st_size))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
