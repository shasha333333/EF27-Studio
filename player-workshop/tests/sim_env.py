# -*- coding: utf-8 -*-
"""批次 2 隔离环境（**复用** cache\\simulation\\batch2，不复制、不清理、不轮换）。

用法：
    import sim_env
    store = sim_env.setup()        # 设好 EF27_* 环境 → 导入 store → 校验隔离

硬约束（2026-12-13 批次 2 P0-A）：
  · 默认只使用现有的 cache\\simulation\\batch2\\root，绝不删除/重拷 3.607 GB 现场；
  · 所有写入路径必须在 BASE 下，否则 store 导入/写入口会直接抛错；
  · 结果文件一律写成 output\\result-<tag>-<stamp>.json，不覆盖旧的 result.json。
"""
import hashlib
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
APP = os.path.join(PROJ, 'app')
BASE = os.path.join(PROJ, 'cache', 'simulation', 'batch2')
ROOT = os.path.join(BASE, 'root')
PROJECT = os.path.join(BASE, 'project')
COMPONENTS = os.path.join(BASE, 'components')
BACKUPS = os.path.join(BASE, 'backups')
STATE = os.path.join(BASE, 'state')
OUTPUT = os.path.join(BASE, 'output')
LOGS = os.path.join(BASE, 'logs')

ENVIRON = {
    'EF27_CARD_LAB_ROOT': ROOT,
    'EF27_WORKSHOP_PROJ': PROJECT,
    'EF27_CARD_LAB_COMPONENTS': COMPONENTS,
    'EF27_CARD_LAB_BACKUPS': BACKUPS,
    'EF27_CARD_LAB_STATE': STATE,
    'EF27_CARD_LAB_SIMULATION': '1',
    'EF27_CARD_LAB_NO_PRUNE': '1',
}


class IsolationError(RuntimeError):
    pass


def _real(path):
    return os.path.normcase(os.path.realpath(os.path.abspath(str(path))))


def _inside(path, base):
    try:
        return os.path.commonpath([_real(path), _real(base)]) == _real(base)
    except ValueError:
        return False


def setup():
    """设环境 + 导入 store + 校验隔离；任何一项不满足都立即抛 IsolationError。"""
    save = os.path.join(ROOT, 'data', 'gateway', 'my-team.sqlite3')
    if not os.path.isfile(save):
        raise IsolationError('隔离现场不存在：%s\n'
                             '本轮要求复用现有现场，不重新复制 CPK；先确认 batch2/root。'
                             % save)
    os.environ.update(ENVIRON)
    for path in (os.path.join(APP, 'lab'), APP):
        if path not in sys.path:
            sys.path.insert(0, path)
    import store

    problems = []
    if not store.SIMULATION:
        problems.append('EF27_CARD_LAB_SIMULATION 未生效')
    if _real(store.SIM_RUN) != _real(BASE):
        problems.append('SIM_RUN=%s 不是 %s' % (store.SIM_RUN, BASE))
    for label, path in (('ROOT', store.ROOT), ('SAVE', store.SAVE),
                        ('COMPONENTS', store.COMPONENTS_DIR),
                        ('BACKUPS', store.BACKUP_DIR), ('STATE', store.STATE),
                        ('INSTALLED', store.INSTALLED), ('PROJ', store.PROJ)):
        if not _inside(path, BASE):
            problems.append('%s=%s 不在 %s 下' % (label, path, BASE))
    if store.game_running():
        problems.append('模拟模式下 game_running() 仍返回 True')
    if problems:
        raise IsolationError('隔离守卫失败：' + '；'.join(problems))
    return store


# ---------------------------------------------------------------- 文件 / 结果

def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def backup_snapshot():
    """备份目录快照（名单+大小+清单哈希）；用于证明“空变更不产生任何备份”。"""
    try:
        names = sorted(os.listdir(BACKUPS))
    except OSError:
        names = []
    files = []
    for name in names:
        path = os.path.join(BACKUPS, name)
        if os.path.isfile(path):
            files.append((name, os.path.getsize(path)))
    manifest = hashlib.sha256(repr(files).encode('utf-8')).hexdigest()
    return {'count': len(files), 'bytes': sum(size for _n, size in files),
            'manifest': manifest, 'files': files}


def output_path(tag):
    """独立时间戳结果文件；绝不覆盖已有 result.json。"""
    os.makedirs(OUTPUT, exist_ok=True)
    stamp = time.strftime('%Y%m%d-%H%M%S')
    path = os.path.join(OUTPUT, 'result-%s-%s.json' % (tag, stamp))
    n = 1
    while os.path.exists(path):
        n += 1
        path = os.path.join(OUTPUT, 'result-%s-%s-%d.json' % (tag, stamp, n))
    return path


def write_result(tag, doc):
    path = output_path(tag)
    with open(path, 'w', encoding='utf-8', newline='\n') as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=1, default=str)
    return path
