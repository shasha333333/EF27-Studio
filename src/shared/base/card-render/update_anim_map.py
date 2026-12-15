# -*- coding: utf-8 -*-
"""重做 `cardrender\\anim-map.csv`：把**基础包**和**更新包**里的 filenameConvTable 合并。

背景（2026-11-29）：游戏读的换算表在更新包 `game\\ProgramData\\KONAMI\\eFootball\\ST\\Download\\dt*.cpk`
里，比基础包 `game\\cpk\\dt200_console_all.cpk` 新（实测多 38 行，含 `0601_555_f02 → 0601_493_f02`）。
只 dump 基础包 → 新期次的卡在预览里会回落成 period 0 的舞台（见 `ef27-card-face` §8.17）。

用法（在游戏根目录）：
    & .\\python\\python.exe -B work\\ef27-card-render\\update_anim_map.py            # 合并并写回
    & .\\python\\python.exe -B work\\ef27-card-render\\update_anim_map.py --dry-run  # 只看差异
"""
import argparse
import csv
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
STUDIO = HERE.parents[3]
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
TARGET = HERE / 'cardrender' / 'anim-map.csv'
DUMP = ROOT / '.tmp' / 'anim-map-dump'
CPK_PY = ROOT / 'Trians' / 'efb27-删卡器V1.5.0' / '程序' / 'cpk.py'
RELPATH = 'common/etc/playercard/filenameConvTable.csv'


def cpks():
    """(标签, 路径)：基础包先、更新包后（后面的覆盖前面的）。"""
    out = [('dt200（基础包）', ROOT / 'game' / 'cpk' / 'dt200_console_all.cpk')]
    dl = ROOT / 'game' / 'ProgramData' / 'KONAMI' / 'eFootball' / 'ST' / 'Download'
    if dl.is_dir():
        for p in sorted(dl.glob('dt*.cpk')):
            out.append((p.stem, p))
    return [(tag, p) for tag, p in out if p.is_file()]


def dump(tag, cpk):
    DUMP.mkdir(parents=True, exist_ok=True)
    dst = DUMP / (cpk.stem + '.csv')
    log = DUMP / (cpk.stem + '.log')
    with log.open('w', encoding='utf-8', errors='replace') as fh:
        subprocess.run([sys.executable, '-B', str(CPK_PY), 'dump', str(cpk), RELPATH, str(dst)],
                       stdout=fh, stderr=subprocess.STDOUT, timeout=600)
    if not dst.is_file():
        raise SystemExit('dump 失败：%s（看 %s）' % (cpk.name, log))
    rows = list(csv.reader(open(dst, encoding='utf-8-sig')))
    return {r[0].strip(): r[1].strip() for r in rows[1:] if len(r) >= 2 and r[0].strip()}


def main():
    ap = argparse.ArgumentParser(description='合并基础包 + 更新包的 filenameConvTable')
    ap.add_argument('--dry-run', action='store_true')
    args = ap.parse_args()

    merged = {}
    for tag, p in cpks():
        table = dump(tag, p)
        added = {k: v for k, v in table.items() if k not in merged}
        merged.update(table)
        print('%-22s %5d 行（新增 %d）' % (tag, len(table), len(added)))

    old = {}
    if TARGET.is_file():
        rows = list(csv.reader(open(TARGET, encoding='utf-8-sig')))
        old = {r[0].strip(): r[1].strip() for r in rows[1:] if len(r) >= 2 and r[0].strip()}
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
