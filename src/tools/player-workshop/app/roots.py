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
STUDIO = PROJ.parents[2]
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
    raise RuntimeError(
        '找不到游戏根目录（需要 data\\gateway\\my-team.sqlite3）。\n'
        '  · 设置环境变量 EF27_CARD_LAB_ROOT / EF27_GAME_ROOT；或\n'
        '  · 在 player-workshop\\app\\root-path.txt 写入游戏根目录。')


GAME_ROOT = game_root()
os.environ.setdefault('EF27_GAME_ROOT', str(GAME_ROOT))
