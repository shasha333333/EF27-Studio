# -*- coding: utf-8 -*-
"""导出教练头像 PNG（走 cue4parse，加密原生包也能出图）。

用法（AES 密钥只用参数/环境变量给，不写进文件）：

    set EF27_AES_KEY=...            # 或者 --key 0x...
    python -B work\\ef27-coach-editor\\导出头像.py

产物：work\\ef27-coach-editor\\_data\\cue\\coach_<id>_.png（界面优先读这里）。
游戏更新后重跑一次即可。

cue4parse 位置：环境变量 EF27_CUE4PARSE / EF27_CUE_TOOL，或 work\\ef27-base\\tool-paths.json。

引擎参数由 cardrender.cue_env 选择：V2 旧环境 GAME_UE4_26；V3 环境 GAME_UE5_7 + usmap。
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
STUDIO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))   # EF27-Studio（开发树）


def _game_root():
    for name in ('EF27_COACH_EDITOR_ROOT', 'EF27_GAME_ROOT'):
        raw = (os.environ.get(name) or '').strip().strip('"')
        if raw:
            return raw
    for hint in (os.path.join(HERE, 'app', 'root-path.txt'),
                 os.path.join(HERE, 'root-path.txt'),
                 os.path.join(STUDIO, 'root-path.txt')):
        try:
            raw = open(hint, encoding='utf-8').read().strip().strip('"')
        except OSError:
            raw = ''
        if raw:
            return raw
    raise SystemExit('找不到游戏根目录：设置 EF27_GAME_ROOT 或在 coach-editor\\app\\root-path.txt 写游戏根')


ROOT = _game_root()

OUT = os.path.join(HERE, '_data', 'cue')


def _cue_env():
    cr_pkg = os.path.join(STUDIO, 'src', 'shared', 'base', 'card-render', 'cardrender')
    if os.path.isdir(cr_pkg) and cr_pkg not in sys.path:
        sys.path.insert(0, cr_pkg)
    import cue_env
    return cue_env


def find_exe(explicit):
    configured = str(_cue_env().cue_exe())
    for cand in (explicit, os.environ.get('EF27_CUE4PARSE'), configured,
                 os.path.join(HERE, 'app', 'vendor', 'cue4parse.exe')):
        if cand and os.path.isfile(cand):
            return cand
    raise SystemExit('找不到 cue4parse.exe（用 --exe 指定，或设 EF27_CUE4PARSE）')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--key', default=os.environ.get('EF27_AES_KEY'),
                    help='AES 密钥（hex，可带 0x）；默认读 EF27_AES_KEY')
    ap.add_argument('--exe', help='cue4parse.exe 路径')
    ap.add_argument('--out', default=OUT, help='输出目录，默认 _data\\cue')
    args = ap.parse_args()

    exe = find_exe(args.exe)
    os.makedirs(args.out, exist_ok=True)
    cue_args = ['-g', 'GAME_UE4_26']
    try:
        cue_env = _cue_env()
        cue_args = cue_env.args('coach')
        if not args.key:
            args.key = cue_env.aes_key()
    except Exception:
        pass
    if not args.key:
        raise SystemExit('需要 AES 密钥：--key 0x...、EF27_AES_KEY，或可读的本地 skill 手册')
    cmd = [exe, '-i', os.path.join(ROOT, 'game'), *cue_args, '-k', args.key,
           '-p', '*Symbol/Coach*', '-f', 'png', '-o', args.out, '-y']
    print('运行：', ' '.join(cmd[:6]), '...')
    proc = subprocess.run(cmd, capture_output=True, text=True, errors='replace')
    tail = (proc.stdout or '') + (proc.stderr or '')
    for line in tail.splitlines()[-6:]:
        print('  ' + line)
    if proc.returncode != 0:
        raise SystemExit('cue4parse 失败，返回码 %s' % proc.returncode)

    count = 0
    # cue4parse 按包路径建子目录；这里拍平到 out 根目录，便于按 coach_<id>_.png 直查
    for dirpath, _dirs, files in os.walk(args.out, topdown=False):
        for name in files:
            if not name.lower().endswith('.png'):
                continue
            src = os.path.join(dirpath, name)
            dst = os.path.join(args.out, name)
            if os.path.abspath(src) != os.path.abspath(dst):
                shutil.move(src, dst)
            count += 1
        if os.path.abspath(dirpath) != os.path.abspath(args.out):
            try:
                os.rmdir(dirpath)
            except OSError:
                pass
    print('导出 %d 张 -> %s' % (count, args.out))
    if count == 0:
        raise SystemExit('一张都没导出，检查 cue4parse 与密钥')


if __name__ == '__main__':
    main()
