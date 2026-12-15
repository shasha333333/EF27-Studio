# -*- coding: utf-8 -*-
"""把改过的 dt870 发布成「游戏真的会收的 live 包」。

步骤（这就是 2026-12-10 验证过的绕行方法）：
1. game\\cpk\\dt870_console_win.cpk  →  ProgramData\\...\\Download\\dt870_console_win.cpk
2. 同一份 →  data\\studio\\pc-native\\releases\\<当前 release>\\dt870_console_win.cpk
3. 更新 data\\gateway\\pc-installed.json 的 live_cpk_sha256
4. 更新 release 目录 manifest.json 的 live_source_sha256 / live_cpk_sha256 / live_cpk_bytes

用法（脚本里 import）：
    import live_publish
    live_publish.publish()            # 真写
    live_publish.publish(dry_run=True)
"""
import hashlib
import json
import os
import re
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))


def _find_root(start):
    """找含 game/cpk 与 data 的游戏根；被别的工具 vendor 到更深的目录也能定位。"""
    env = os.environ.get('EF27_GAME_ROOT')
    if env and os.path.isdir(os.path.join(env, 'game', 'cpk')):
        return os.path.abspath(env)
    hint = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(start)))), 'root-path.txt')
    try:
        with open(hint, encoding='utf-8') as fh:
            raw = fh.read().strip().strip('"')
    except OSError:
        raw = ''
    if raw and os.path.isdir(os.path.join(raw, 'game', 'cpk')) and os.path.isdir(os.path.join(raw, 'data')):
        return os.path.abspath(raw)
    d = start
    for _ in range(8):
        if os.path.isdir(os.path.join(d, 'game', 'cpk')) and os.path.isdir(os.path.join(d, 'data')):
            return d
        parent = os.path.dirname(d)
        if parent == d:
            break
        d = parent
    raise RuntimeError('找不到游戏根目录（需要 game/cpk 与 data）：设置 EF27_GAME_ROOT 或在 Studio 根目录写 root-path.txt')


ROOT = _find_root(HERE)

LIVE_DEFAULT = 'dt870_console_win.cpk'
DT870 = os.path.join(ROOT, 'game', 'cpk', LIVE_DEFAULT)
DOWNLOAD = os.path.join(ROOT, 'game', 'ProgramData', 'KONAMI', 'eFootball', 'ST', 'Download',
                        LIVE_DEFAULT)
INSTALLED = os.path.join(ROOT, 'data', 'gateway', 'pc-installed.json')


def _release_dir(name=LIVE_DEFAULT):
    with open(INSTALLED, encoding='utf-8') as fh:
        doc = json.load(fh)
    rel = doc.get('release') or ''
    path = os.path.join(ROOT, rel.replace('\\', os.sep)) if rel else ''
    if path and os.path.isdir(path):
        return path
    base = os.path.join(ROOT, 'data', 'studio', 'pc-native', 'releases')
    cands = [os.path.join(base, name_) for name_ in os.listdir(base)]
    cands = [p for p in cands if os.path.isfile(os.path.join(p, name))]
    if not cands:
        raise RuntimeError('找不到当前 release 目录')
    return max(cands, key=os.path.getmtime)


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def current_recorded():
    with open(INSTALLED, encoding='utf-8') as fh:
        return json.load(fh).get('live_cpk_sha256')


def publish(dry_run=False, name=LIVE_DEFAULT):
    """把 game\\cpk\\<name> 同步成 live 包；返回摘要 dict。"""
    dt = os.path.join(ROOT, 'game', 'cpk', name)
    dl = os.path.join(ROOT, 'game', 'ProgramData', 'KONAMI', 'eFootball', 'ST', 'Download', name)
    rel_dir = _release_dir(name)
    rel_cpk = os.path.join(rel_dir, name)
    manifest = os.path.join(rel_dir, 'manifest.json')

    new = sha256(dt)
    size = os.path.getsize(dt)
    old = current_recorded()
    dl_sha = sha256(dl) if os.path.isfile(dl) else ''
    info = {'old': old, 'new': new, 'bytes': size, 'release_dir': rel_dir,
            'download_needs_copy': dl_sha != new}

    if dry_run:
        return info

    shutil.copyfile(dt, rel_cpk)
    if info['download_needs_copy']:
        try:
            shutil.copyfile(dt, dl)
        except PermissionError:
            raise RuntimeError('Download 里的 dt870 被占用（游戏没关？），先退出游戏再试。')

    if old and old != new:
        with open(INSTALLED, encoding='utf-8') as fh:
            inst = fh.read()
        if old not in inst:
            raise RuntimeError('pc-installed.json 里找不到记录的哈希 %s' % old)
        with open(INSTALLED, 'w', encoding='utf-8', newline='\n') as fh:
            fh.write(inst.replace(old, new))

    with open(manifest, encoding='utf-8') as fh:
        man = fh.read()
    man2 = man.replace(old, new) if old and old != new else man
    m = re.search(r'"live_cpk_bytes":\s*(\d+)', man2)
    if m and int(m.group(1)) != size:
        man2 = man2[:m.start(1)] + str(size) + man2[m.end(1):]
    if man2 != man:
        with open(manifest, 'w', encoding='utf-8', newline='\n') as fh:
            fh.write(man2)

    info['download_sha'] = sha256(dl)
    info['release_sha'] = sha256(rel_cpk)
    return info
