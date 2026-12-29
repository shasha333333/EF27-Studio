# -*- coding: utf-8 -*-
"""EF27 存档备份通用机制。

所有会写 ``data\\gateway\\my-team.sqlite3`` 的工具，写前调用 ``backup()``：
  * 把主库连同 ``-wal`` / ``-shm`` 整份复制到工具自己的备份目录；
  * 按统一配置轮转：保留最老的「初始存档」若干份 + 最新若干份。

统一配置在共享底座 ``save-backup.json``（或环境变量
``EF27_SAVE_BACKUP_CONFIG`` 指向别的文件）::

    {"format": "ef27-save-backup-v1", "keep_baseline": 1, "keep_latest": 2}

备份文件名支持 ``{stamp}`` / ``{tag}`` 占位符；时间戳格式 ``YYYYMMDD-HHMMSS``，
同一秒内重复写入会自动顺延，不覆盖已有备份。
"""
import json
import os
import re
import shutil
import time
from pathlib import Path

CONFIG_NAME = 'save-backup.json'
CONFIG_FORMAT = 'ef27-save-backup-v1'
COMPANION_SUFFIXES = ('-wal', '-shm')
STAMP_FORMAT = '%Y%m%d-%H%M%S'
_STAMP_RE = re.compile(r'(\d{8}(?:-\d{6})?)')


def config_path():
    """统一配置路径：环境变量 → 模块同目录 → 上一级目录。"""
    env = (os.environ.get('EF27_SAVE_BACKUP_CONFIG') or '').strip().strip('"')
    if env:
        return Path(env)
    here = Path(__file__).resolve().parent
    for base in (here, here.parent):
        candidate = base / CONFIG_NAME
        if candidate.is_file():
            return candidate
    raise RuntimeError('缺少统一存档备份配置 %s（共享底座 libs/）' % CONFIG_NAME)


def policy():
    """读取并校验统一配置，返回 keep_baseline / keep_latest。"""
    path = config_path()
    try:
        doc = json.loads(path.read_text('utf-8'))
    except (OSError, ValueError) as exc:
        raise RuntimeError('读不了存档备份配置 %s：%s' % (path, exc))
    if not isinstance(doc, dict) or doc.get('format') != CONFIG_FORMAT:
        raise RuntimeError('存档备份配置格式不对（需要 %s）：%s' % (CONFIG_FORMAT, path))
    keep_baseline = doc.get('keep_baseline')
    keep_latest = doc.get('keep_latest')
    for name, value in (('keep_baseline', keep_baseline), ('keep_latest', keep_latest)):
        if not isinstance(value, int) or isinstance(value, bool) or value < 0:
            raise RuntimeError('save-backup.json 的 %s 必须是非负整数' % name)
    if keep_baseline + keep_latest < 1:
        raise RuntimeError('save-backup.json 至少要保留 1 份备份')
    return {'keep_baseline': keep_baseline, 'keep_latest': keep_latest,
            'config': str(path)}


def _unique_stamp(backup_dir, name_pattern, tag=''):
    target_dir = Path(backup_dir)
    now = time.time()
    for _ in range(120):
        stamp = time.strftime(STAMP_FORMAT, time.localtime(now))
        if not (target_dir / name_pattern.format(stamp=stamp, tag=tag)).exists():
            return stamp
        now += 1
    raise RuntimeError('备份时间戳连续撞号：%s' % (target_dir,))


def snapshot(save_path, backup_dir, name_pattern='my-team-{stamp}.sqlite3', *,
             stamp=None, tag='', min_size=0):
    """复制存档（含 -wal/-shm）到备份目录，返回备份文件 Path。

    stamp 为空时自动取不撞号的时间戳；min_size 用于写入前确认备份不是空文件。
    """
    save_path = Path(save_path)
    backup_dir = Path(backup_dir)
    if not save_path.is_file():
        raise RuntimeError('找不到存档：%s' % save_path)
    backup_dir.mkdir(parents=True, exist_ok=True)
    if not stamp:
        stamp = _unique_stamp(backup_dir, name_pattern, tag)
    dst = backup_dir / name_pattern.format(stamp=stamp, tag=tag)
    shutil.copy2(save_path, dst)
    for suffix in COMPANION_SUFFIXES:
        src = Path(str(save_path) + suffix)
        target = Path(str(dst) + suffix)
        if src.is_file():
            shutil.copy2(src, target)
        elif target.is_file():
            target.unlink()
    size = dst.stat().st_size
    if min_size and size < min_size:
        for suffix in ('',) + COMPANION_SUFFIXES:
            bad = Path(str(dst) + suffix)
            if bad.is_file():
                bad.unlink()
        raise RuntimeError('备份文件异常小（%d B），停止操作' % size)
    return dst


def _sort_key(path):
    """按文件名里的时间戳排序；没有时间戳的退回 mtime。"""
    match = _STAMP_RE.search(path.name)
    if match:
        return (match.group(1), path.name)
    try:
        return (time.strftime(STAMP_FORMAT, time.localtime(path.stat().st_mtime)), path.name)
    except OSError:
        return ('', path.name)


def keep_indices(total, *, keep_baseline=None, keep_latest=None):
    """items 按从旧到新排序时，返回应保留的下标集合。"""
    pol = policy()
    kb = pol['keep_baseline'] if keep_baseline is None else int(keep_baseline)
    kl = pol['keep_latest'] if keep_latest is None else int(keep_latest)
    count = max(int(total), 0)
    kb = max(kb, 0)
    kl = max(kl, 0)
    keep = set(range(min(kb, count)))
    if kl:
        keep.update(range(max(0, count - kl), count))
    return keep


def prune(backup_dir, glob_pattern='my-team-*.sqlite3', *,
          keep_baseline=None, keep_latest=None, dry_run=False):
    """按统一配置轮转备份目录中匹配 glob_pattern 的存档文件（含 -wal/-shm）。"""
    backup_dir = Path(backup_dir)
    files = sorted(backup_dir.glob(glob_pattern), key=_sort_key) if backup_dir.is_dir() else []
    keep = keep_indices(len(files), keep_baseline=keep_baseline, keep_latest=keep_latest)
    kept, dropped, removed = [], [], []
    for idx, path in enumerate(files):
        if idx in keep:
            kept.append(path)
            continue
        dropped.append(path)
        if dry_run:
            continue
        for suffix in ('',) + COMPANION_SUFFIXES:
            target = Path(str(path) + suffix)
            if target.is_file():
                try:
                    target.unlink()
                    removed.append(target)
                except OSError:
                    pass
    return {'keep': [p.name for p in kept], 'drop': [p.name for p in dropped],
            'removed': [p.name for p in removed], 'dry_run': dry_run}


def backup(save_path, backup_dir, name_pattern='my-team-{stamp}.sqlite3', *,
           glob_pattern='my-team-*.sqlite3', stamp=None, tag='', min_size=0):
    """写入前备份 + 按统一配置轮转，返回备份文件 Path。"""
    dst = snapshot(save_path, backup_dir, name_pattern, stamp=stamp, tag=tag,
                   min_size=min_size)
    prune(backup_dir, glob_pattern)
    return dst
