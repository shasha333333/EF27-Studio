# -*- coding: utf-8 -*-
"""把本工具依赖的模块同步到 app\\vendor\\（工具自包含用）。

改完 work\\ef27-local-mods\\local_mods.py、work\\ef27-coach-link\\live_publish.py
或 coach_link_edit.py 之后跑一次：

    python -B work\\ef27-coach-editor\\同步依赖.py
"""
import os
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))
STUDIO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))   # EF27-Studio（开发树）

VENDOR = os.path.join(HERE, 'app', 'vendor')
SOURCES = [
    (os.path.join(STUDIO, 'src', 'shared', 'base', 'libs', 'local_mods.py'), 'local_mods.py'),
    (os.path.join(STUDIO, 'src', 'shared', 'base', 'libs', 'live_publish.py'), 'live_publish.py'),
    (os.path.join(STUDIO, 'src', 'shared', 'base', 'libs', 'save_backup.py'), 'save_backup.py'),
    (os.path.join(STUDIO, 'src', 'shared', 'base', 'libs', 'save-backup.json'), 'save-backup.json'),
    (os.path.join(HERE, 'app', 'vendor', 'coach_link_edit.py'), 'coach_link_edit.py'),
]


def main():
    os.makedirs(VENDOR, exist_ok=True)
    for src, name in SOURCES:
        dst = os.path.join(VENDOR, name)
        if os.path.abspath(src) == os.path.abspath(dst):
            print('已是自身，跳过', name)
            continue
        if not os.path.isfile(src):
            print('缺少 %s，跳过' % src)
            continue
        shutil.copy2(src, os.path.join(VENDOR, name))
        print('同步', name, os.path.getsize(src), 'B')
    pkg = os.path.join(STUDIO, 'src', 'shared', 'base', 'mod-pack', 'modpack')
    dst = os.path.join(VENDOR, 'modpack')
    if os.path.isdir(pkg):
        shutil.rmtree(dst, ignore_errors=True)
        shutil.copytree(pkg, dst, ignore=shutil.ignore_patterns('__pycache__'))
        print('同步 modpack\\（%d 个文件）' % len(os.listdir(dst)))
    print('完成：', VENDOR)


if __name__ == '__main__':
    main()
