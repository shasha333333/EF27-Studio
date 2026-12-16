# -*- coding: utf-8 -*-
r"""打「教练修改器」发行包（只允许用这个脚本出包，不要手工压 zip）。

产物：
    dist\ef27-coach-editor-v<版本>\        解压/复制到游戏的 work\ 下即可用
    dist\ef27-coach-editor-v<版本>.zip

用法：
    python -B 打包.py                     # 默认不带头像缓存
    python -B 打包.py --with-portraits     # 连 _data\cue 一起带上
    python -B 打包.py --out <目录> --zip <zip>
"""
import argparse
import shutil
import zipfile
from pathlib import Path

VERSION = '0.5.2'

HERE = Path(__file__).resolve().parent
STUDIO = HERE.parents[2]
DIST = STUDIO / 'dist' / ('ef27-coach-editor-v%s' % VERSION)
ZIP = STUDIO / 'dist' / ('ef27-coach-editor-v%s.zip' % VERSION)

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


def build(out_dir, zip_path, *, with_portraits=False, zip_too=True):
    out = Path(out_dir)
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    if not (HERE / 'app').is_dir():
        raise SystemExit('缺少 app\\，先确认工具目录完整')
    shutil.copytree(HERE / 'app', out / 'app',
                    ignore=shutil.ignore_patterns('__pycache__', '_tmp', '*.pyc', '*.pyo',
                                                  '*.bak*', 'root-path.txt'))
    usage = HERE / '使用说明.txt'
    if not usage.is_file():
        raise SystemExit('缺少 使用说明.txt，发行包必须有面向用户的使用说明')
    shutil.copy2(usage, out / '使用说明.txt')
    if with_portraits:
        cue = HERE / '_data' / 'cue'
        if cue.is_dir():
            shutil.copytree(cue, out / '_data' / 'cue',
                            ignore=shutil.ignore_patterns('*.tmp'))
    launcher = HERE / '打开教练修改器.cmd'
    if launcher.is_file():
        shutil.copy2(launcher, out / '打开教练修改器.cmd')
    else:
        (out / '打开教练修改器.cmd').write_bytes(LAUNCHER.encode('gbk'))
    files = sum(1 for p in out.rglob('*') if p.is_file())
    size = sum(p.stat().st_size for p in out.rglob('*') if p.is_file())
    print('目录：%s  %d 个文件 %.1f KB' % (out, files, size / 1024))
    if zip_too:
        target = Path(zip_path)
        if target.exists():
            target.unlink()
        with zipfile.ZipFile(target, 'w', zipfile.ZIP_DEFLATED) as zf:
            for p in sorted(out.rglob('*')):
                if p.is_file():
                    zf.write(p, Path(out.name) / p.relative_to(out))
        print('压缩包：%s  %.1f KB' % (target, target.stat().st_size / 1024))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--with-portraits', action='store_true',
                    help='把 _data\\cue 的头像 PNG 一起打进包（约 8 MB）')
    ap.add_argument('--dir-only', action='store_true', help='只出目录，不压 zip')
    ap.add_argument('--out', help='只出到指定目录（默认 dist\\ef27-coach-editor-v%s）' % VERSION)
    ap.add_argument('--zip', default=str(ZIP))
    args = ap.parse_args()
    build(Path(args.out) if args.out else DIST, args.zip,
          with_portraits=args.with_portraits, zip_too=not args.dir_only)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
