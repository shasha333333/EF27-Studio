# -*- coding: utf-8 -*-
r"""工坊配置项（**文档配置**）：app\data\lab\config.json

这里只放「会影响出卡范围」的参数，方便随时改、随时看，不用改代码：

    {
      "format": "ef27-workshop-config-v1",
      "person_range": {"start": 45001, "end": 45100,
                       "note": "自造 person 自动分配号段（含端点）"}
    }

规则（2026-12-13 用户定）：
  · `add` / `template` 自动分配 person 时**只在这个号段内自增**，用完直接报错，
    **不会**自动扩张到号段外 —— 防止自造 person 满天飞、影响面扩大；
  · 显式 `--person <号>` 不受号段限制（排障/特殊用途），CLI 会给一行警告；
  · 改号段只改这个文件，改完下次运行即生效（不需要重新打包）。

文件不存在时按内置默认值（45001..45100）运行；`工坊CLI.cmd config --init` 生成一份可编辑的。
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
# HERE = work\ef27-player-workshop\app\lab -> 持久数据在 app\data\lab\
DATA_DIR = os.path.normpath(os.path.join(HERE, '..', 'data', 'lab'))
PATH = os.path.join(DATA_DIR, 'config.json')

FMT = 'ef27-workshop-config-v1'
DEFAULT_START = 45001
DEFAULT_END = 45100
PERSON_MAX = 0x0FFFFFFF            # 卡号 person 段 28 bit

NOTE = '自造 person 自动分配号段（含端点）；用完报错，不会自动超出'


def path():
    return PATH


def exists():
    return os.path.isfile(PATH)


def load():
    """读配置（容错）：文件缺失/损坏都退回默认值，不抛异常。"""
    doc = {}
    try:
        with open(PATH, encoding='utf-8') as fh:
            doc = json.load(fh) or {}
    except (OSError, ValueError):
        doc = {}
    return doc if isinstance(doc, dict) else {}


def person_range():
    """(start, end)：person 自动分配号段，已做范围与顺序校验。"""
    rng = load().get('person_range')
    if isinstance(rng, dict):
        start = int(rng.get('start', DEFAULT_START))
        end = int(rng.get('end', DEFAULT_END))
    elif isinstance(rng, (list, tuple)) and len(rng) == 2:
        start, end = int(rng[0]), int(rng[1])
    else:
        start, end = DEFAULT_START, DEFAULT_END
    if not 0 <= start <= end <= PERSON_MAX:
        raise RuntimeError('配置项 person_range 不合法：%r（要求 0 <= start <= end <= %d，'
                           '见 %s）' % (rng, PERSON_MAX, PATH))
    return start, end


def in_range(person):
    start, end = person_range()
    return start <= int(person) <= end


def describe():
    """给 CLI / GUI 的只读视图。"""
    start, end = person_range()
    return {'format': FMT, 'path': PATH, 'exists': exists(),
            'person_range': {'start': start, 'end': end, 'count': end - start + 1,
                             'note': NOTE},
            'defaults': {'person_range': [DEFAULT_START, DEFAULT_END]}}


def write_default(force=False):
    """写一份带注释的默认配置；已存在且没 --force 时不覆盖。"""
    if exists() and not force:
        return {'status': 'exists', 'path': PATH}
    os.makedirs(DATA_DIR, exist_ok=True)
    doc = {'format': FMT,
           'person_range': {'start': DEFAULT_START, 'end': DEFAULT_END, 'note': NOTE}}
    with open(PATH, 'w', encoding='utf-8', newline='\n') as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=2)
        fh.write('\n')
    return {'status': 'written', 'path': PATH}
