# -*- coding: utf-8 -*-
"""打「教练修改器」发行包（只允许用这个脚本出包，不要手工压 zip）。

产物：
    _dist\\ef27-coach-editor-v<版本>\\        解压/复制到游戏的 work\\ 下即可用
    _dist\\efb27-coach-editor-v<版本>.zip

用法：
    python -B work\\ef27-coach-editor\\打包.py                     # 默认不带头像缓存
    python -B work\\ef27-coach-editor\\打包.py --with-portraits     # 连 _data\\cue 一起带上
"""
import argparse
import os
import shutil
import sys
import zipfile

VERSION = '0.5.1'

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = HERE
while not os.path.isdir(os.path.join(ROOT, 'game', 'cpk')):
    parent = os.path.dirname(ROOT)
    if parent == ROOT:
        raise SystemExit('找不到游戏根目录（含 game\\cpk）')
    ROOT = parent

DIST = os.path.join(ROOT, '_dist', 'ef27-coach-editor-v%s' % VERSION)
ZIP = os.path.join(ROOT, '_dist', 'efb27-coach-editor-v%s.zip' % VERSION)

LAUNCHER = (
    '@echo off\r\n'
    'setlocal\r\n'
    'set PYTHONDONTWRITEBYTECODE=1\r\n'
    'cd /d "%~dp0"\r\n'
    'rem 本工具要放在游戏的 work\\ 下（例如 work\\ef27-coach-editor\\）。\r\n'
    'rem 只用 -I -B，不能加 -S（-S 会砍掉 site-packages，PIL 没了头像会解码失败）。\r\n'
    'if not exist "..\\..\\python\\pythonw.exe" (\r\n'
    '  echo [错误] 请把 ef27-coach-editor 文件夹解压到游戏的 work\\ 下再运行。\r\n'
    '  pause\r\n'
    '  exit /b 1\r\n'
    ')\r\n'
    'start "" "..\\..\\python\\pythonw.exe" -I -B "%~dp0app\\coach_editor.py"\r\n'
)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--with-portraits', action='store_true',
                    help='把 _data\\cue 的头像 PNG 一起打进包（约 8 MB）')
    args = ap.parse_args()

    if not os.path.isdir(os.path.join(HERE, 'app')):
        raise SystemExit('缺少 app\\，先确认工具目录完整')
    shutil.rmtree(DIST, ignore_errors=True)
    os.makedirs(DIST)

    shutil.copytree(os.path.join(HERE, 'app'), os.path.join(DIST, 'app'),
                    ignore=shutil.ignore_patterns('__pycache__', '_tmp', '*.pyc',
                                                  'root-path.txt'))
    # 发行包只放「使用说明」，开发 README 不进包
    usage = os.path.join(HERE, '使用说明.txt')
    if not os.path.isfile(usage):
        raise SystemExit('缺少 使用说明.txt，发行包必须有面向用户的使用说明')
    shutil.copy2(usage, os.path.join(DIST, '使用说明.txt'))
    if args.with_portraits:
        cue = os.path.join(HERE, '_data', 'cue')
        if os.path.isdir(cue):
            shutil.copytree(cue, os.path.join(DIST, '_data', 'cue'),
                            ignore=shutil.ignore_patterns('*.tmp'))
    launcher = os.path.join(HERE, '打开教练修改器.cmd')
    dst_launcher = os.path.join(DIST, '打开教练修改器.cmd')
    if os.path.isfile(launcher):
        shutil.copy2(launcher, dst_launcher)      # 与工具目录里的启动器保持一致
    else:
        with open(dst_launcher, 'wb') as fh:
            fh.write(LAUNCHER.encode('gbk'))

    files = 0
    with zipfile.ZipFile(ZIP, 'w', zipfile.ZIP_DEFLATED) as zf:
        for dirpath, _dirs, names in os.walk(DIST):
            for name in names:
                full = os.path.join(dirpath, name)
                arc = os.path.join('ef27-coach-editor-v%s' % VERSION,
                                   os.path.relpath(full, DIST))
                zf.write(full, arc)
                files += 1
    size = os.path.getsize(ZIP)
    print('目录：%s' % os.path.relpath(DIST, ROOT))
    print('压缩包：%s  %.1f KB  %d 个文件' % (os.path.relpath(ZIP, ROOT), size / 1024, files))
    print('用法：解压到任意位置后双击「打开教练修改器.cmd」；首次会问游戏根目录（含 python 与 data\\gateway）。')


if __name__ == '__main__':
    main()
