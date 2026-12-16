# -*- coding: utf-8 -*-
"""球员工坊根目录解析：游戏根（存档/CPK）与 Studio 根（代码/共享底座）分离。

- 游戏根：EF27_CARD_LAB_ROOT（隔离/模拟）→ EF27_GAME_ROOT → app/root-path.txt → 工具目录 root-path.txt。
- STUDIO 根：由代码位置推导（.../EF27-Studio/player-workshop/app -> EF27-Studio），
  共享底座在 STUDIO/base；不再到游戏根下面找 work。
"""
import os
from pathlib import Path

APP = Path(__file__).resolve().parent
PROJ = APP.parent
# 开发树：共享底座在 Studio/src/shared/base；发行包：底座随包放在 <包>/src/shared/base。
STUDIO = PROJ if (PROJ / 'src' / 'shared' / 'base').is_dir() else PROJ.parents[2]
BASE = STUDIO / 'src' / 'shared' / 'base'
SAVE_REL = Path('data') / 'gateway' / 'my-team.sqlite3'


def _looks_like_root(path):
    try:
        return (Path(path) / SAVE_REL).is_file()
    except OSError:
        return False


def game_root():
    for name in ('EF27_CARD_LAB_ROOT', 'EF27_GAME_ROOT'):
        raw = (os.environ.get(name) or '').strip().strip('"')
        if raw and _looks_like_root(raw):
            return Path(raw).resolve()
    for base in (APP, PROJ):
        hint = base / 'root-path.txt'
        try:
            raw = hint.read_text(encoding='utf-8').strip().strip('"')
        except OSError:
            continue
        if raw and _looks_like_root(raw):
            return Path(raw).resolve()
    # 发行包通常放在 <游戏目录>\work\<工具> 下，向上找存档即可。
    for start in (PROJ, APP):
        d = Path(start).resolve()
        for _ in range(7):
            if _looks_like_root(d):
                return d
            if d.parent == d:
                break
            d = d.parent
    raise RuntimeError(
        '找不到游戏根目录（需要 data\\gateway\\my-team.sqlite3）。\n'
        '  · 设置环境变量 EF27_CARD_LAB_ROOT / EF27_GAME_ROOT；或\n'
        '  · 在 player-workshop\\app\\root-path.txt 写入游戏根目录。')


GAME_ROOT = game_root()
os.environ.setdefault('EF27_GAME_ROOT', str(GAME_ROOT))
