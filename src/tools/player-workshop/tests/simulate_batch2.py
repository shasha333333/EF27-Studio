# -*- coding: utf-8 -*-
"""批次 2 隔离模拟（唯一入口）。

默认**复用** `cache\\simulation\\batch2\\`：不删除、不重建、不重新复制 live CPK。
只有显式 `--fresh` 才会新建一个带唯一时间戳的目录（旧现场永远不删）。

流程：
    1. 隔离守卫（子进程 import store，实际路径必须落本轮隔离根内；失败立即终止）
    2. GUI 冒烟（logs\\gui_smoke-<stamp>.log）
    3. 数据 worker（logs\\worker-<stamp>.log；结果写 output\\result-worker-<stamp>.json）
"""
import argparse
import glob
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
APP = os.path.join(PROJ, 'app')
for path in (os.path.join(APP, 'lab'), APP, HERE):
    if path not in sys.path:
        sys.path.insert(0, path)

BASE = os.path.join(PROJ, 'cache', 'simulation', 'batch2')


def _live_game_root():
    for hint in (os.path.join(APP, 'root-path.txt'),
                 os.path.join(os.path.dirname(PROJ), 'root-path.txt')):
        try:
            raw = open(hint, encoding='utf-8').read().strip().strip('"')
        except OSError:
            raw = ''
        if raw and os.path.isfile(os.path.join(raw, 'data', 'gateway', 'my-team.sqlite3')):
            return raw
    raw = (os.environ.get('EF27_GAME_ROOT') or '').strip().strip('"')
    if raw:
        return raw
    raise RuntimeError('找不到 live 游戏根目录：设置 EF27_GAME_ROOT 或在 Studio 根目录写 root-path.txt')


def _python():
    cand = os.path.join(_live_game_root(), 'python', 'python.exe')
    return cand if os.path.isfile(cand) else (sys.executable or 'python')


def _env_for(base):
    root = os.path.join(base, 'root')
    return {
        'EF27_CARD_LAB_ROOT': root,
        'EF27_WORKSHOP_PROJ': os.path.join(base, 'project'),
        'EF27_CARD_LAB_COMPONENTS': os.path.join(base, 'components'),
        'EF27_CARD_LAB_BACKUPS': os.path.join(base, 'backups'),
        'EF27_CARD_LAB_STATE': os.path.join(base, 'state'),
        'EF27_CARD_LAB_SIMULATION': '1',
        'EF27_CARD_LAB_NO_PRUNE': '1',
        'PYTHONIOENCODING': 'utf-8',
    }


def _real(path):
    return os.path.normcase(os.path.realpath(os.path.abspath(str(path))))


def _inside(path, base):
    try:
        return os.path.commonpath([_real(path), _real(base)]) == _real(base)
    except ValueError:
        return False


PROBE = ("import sys, json; sys.path.insert(0, %r); import store; "
         "print(json.dumps({'sim': store.SIMULATION, 'root': store.ROOT, "
         "'run': store.SIM_RUN, 'save': store.SAVE, "
         "'components': store.COMPONENTS_DIR, 'backups': store.BACKUP_DIR, "
         "'state': store.STATE, 'proj': store.PROJ}))"
         % os.path.join(APP, 'lab'))


def check_isolation(env, base):
    """子进程实际 import store，确认所有写入路径都在本轮隔离根内。"""
    out = tempfile.NamedTemporaryFile(delete=False, suffix='.out')
    err = tempfile.NamedTemporaryFile(delete=False, suffix='.err')
    out.close()
    err.close()
    child_env = {k: v for k, v in os.environ.items() if not k.startswith('EF27_')}
    child_env.update(env)
    try:
        with open(out.name, 'wb') as fout, open(err.name, 'wb') as ferr:
            proc = subprocess.run([_python(), '-B', '-c', PROBE], cwd=PROJ,
                                  env=child_env, stdout=fout, stderr=ferr, timeout=300)
        stdout = open(out.name, encoding='utf-8', errors='replace').read()
        stderr = open(err.name, encoding='utf-8', errors='replace').read()
    finally:
        for path in (out.name, err.name):
            try:
                os.remove(path)
            except OSError:
                pass
    if proc.returncode != 0:
        raise RuntimeError('隔离守卫失败（rc=%s）：%s'
                           % (proc.returncode, (stderr or stdout)[-600:]))
    doc = json.loads(stdout.strip().splitlines()[-1])
    problems = []
    if not doc.get('sim'):
        problems.append('SIMULATION 未生效')
    for key in ('root', 'save', 'components', 'backups', 'state', 'proj'):
        if not _inside(doc[key], base):
            problems.append('%s=%s 不在 %s 下' % (key, doc[key], base))
    if problems:
        raise RuntimeError('隔离守卫失败：' + '；'.join(problems))
    print('ISOLATION OK', json.dumps({k: doc[k] for k in ('root', 'save', 'components',
                                                          'backups', 'state', 'proj')},
                                     ensure_ascii=False))
    return doc


def _copy_file(src, dst):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copy2(src, dst)


def _snapshot_sqlite(src, dst):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if os.path.exists(dst):
        os.remove(dst)
    con = sqlite3.connect(src)
    try:
        out = sqlite3.connect(dst)
        try:
            con.backup(out)
        finally:
            out.close()
    finally:
        con.close()


def build_fresh(base):
    """新建唯一目录（不删旧现场）；只在显式 --fresh 时用。"""
    import store                       # live 模式（父进程没有 EF27_* 覆盖）
    live_cpk = store.live_path()
    live_save = store.SAVE
    comp_src = store.COMPONENTS_DIR
    installed = store.INSTALLED
    release = store.release_dir()
    rel_name = os.path.basename(release)
    root = os.path.join(base, 'root')
    for rel in ('game/cpk',
                'game/ProgramData/KONAMI/eFootball/ST/Download',
                'data/gateway',
                'data/studio/pc-native/releases/' + rel_name,
                'work/ef27-base',
                'runtime'):
        os.makedirs(os.path.join(root, *rel.split('/')), exist_ok=True)
    name = os.path.basename(live_cpk)
    _copy_file(live_cpk, os.path.join(root, 'game', 'cpk', name))
    _copy_file(live_cpk, os.path.join(root, 'game', 'ProgramData', 'KONAMI', 'eFootball',
                                      'ST', 'Download', name))
    _copy_file(live_cpk, os.path.join(root, 'data', 'studio', 'pc-native', 'releases',
                                      rel_name, name))
    _copy_file(os.path.join(release, 'manifest.json'),
               os.path.join(root, 'data', 'studio', 'pc-native', 'releases', rel_name,
                            'manifest.json'))
    _copy_file(installed, os.path.join(root, 'data', 'gateway', 'pc-installed.json'))
    _snapshot_sqlite(live_save, os.path.join(root, 'data', 'gateway', 'my-team.sqlite3'))
    _copy_tree(os.path.join(PROJ, '..', '..', 'shared', 'base', 'libs'),
               os.path.join(root, 'work', 'ef27-base', 'libs'))
    _copy_file(os.path.join(_live_game_root(), 'runtime', 'native_cpk.pyd'),
               os.path.join(root, 'runtime', 'native_cpk.pyd'))
    _copy_tree(comp_src, os.path.join(base, 'components'))
    for sub in ('output', 'logs', 'backups', 'state'):
        os.makedirs(os.path.join(base, sub), exist_ok=True)
    print('FRESH BASE', base)


def _copy_tree(src, dst):
    if os.path.isdir(dst):
        raise RuntimeError('fresh 目标已存在，拒绝覆盖：%s' % dst)
    shutil.copytree(src, dst)


def _run(py, script, env, log_path, timeout=1800):
    os.makedirs(os.path.dirname(log_path), exist_ok=True)
    child_env = {k: v for k, v in os.environ.items() if not k.startswith('EF27_')}
    child_env.update(env)
    with open(log_path, 'wb') as fh:
        proc = subprocess.run([py, '-B', script], cwd=PROJ, env=child_env,
                              stdout=fh, stderr=subprocess.STDOUT, timeout=timeout)
    return proc.returncode


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--fresh', action='store_true',
                        help='新建唯一目录（不会删除现有 3.607 GB 现场）')
    args = parser.parse_args()
    stamp = time.strftime('%Y%m%d-%H%M%S')

    base = BASE
    if args.fresh:
        base = os.path.join(PROJ, 'cache', 'simulation', 'batch2-%s' % stamp)
        if os.path.exists(base):
            raise RuntimeError('fresh 目录已存在：%s' % base)
        build_fresh(base)
    else:
        save = os.path.join(base, 'root', 'data', 'gateway', 'my-team.sqlite3')
        if not os.path.isfile(save):
            raise RuntimeError('隔离现场不存在：%s（默认只复用，不重新复制 CPK）' % save)

    env = _env_for(base)
    check_isolation(env, base)

    py = _python()
    gui_log = os.path.join(base, 'logs', 'gui_smoke-%s.log' % stamp)
    rc = _run(py, os.path.join(HERE, 'gui_smoke_batch2.py'), env, gui_log, timeout=900)
    print('GUI_LOG', gui_log)
    if rc != 0:
        print('GUI smoke failed; see', gui_log)
        return 2

    worker_log = os.path.join(base, 'logs', 'worker-%s.log' % stamp)
    started = time.time()
    rc = _run(py, os.path.join(HERE, 'sim_batch2_worker.py'), env, worker_log, timeout=3600)
    print('WORKER_LOG', worker_log, 'WORKER_RC', rc)
    results = [p for p in glob.glob(os.path.join(base, 'output', 'result-worker-*.json'))
               if os.path.getmtime(p) >= started - 5]
    print('RESULT', max(results, key=os.path.getmtime) if results else '(missing)')
    return 0 if rc == 0 and results else 1


if __name__ == '__main__':
    raise SystemExit(main())
