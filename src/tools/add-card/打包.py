# -*- coding: utf-8 -*-
"""打「加卡器」发行包（v1.8 布局：解压到 <游戏目录>\\work\\ 下）。

包根目录只放三个文件，其余全在 app\\ 里：
    打开加卡器.cmd / 诊断.cmd / 使用说明.txt
    app\\addcard.py、addcard_ui.py、*.json、card-index.dat、workshop_art.py、
    app\\cardrender\\（cue4parse / ffmpeg 从游戏环境读取）
    （cache\\ backups\\ art-cache\\ logs\\ settings.json 运行时落在 app\\ 里，根目录永远干净）

用法（仓库根目录）：
    python -B work\\ef27-add-card\\打包.py            # 出目录 + zip
    python -B work\\ef27-add-card\\打包.py --dir-only # 只出目录，不压 zip

产物：
    _dist\\ef27-add-card-v1.8\\
    _dist\\efb27养成版--加卡器v1.8.zip

依赖：
    work\\ef27-card-render\\cardrender\\        渲染库（整目录复制到 app\\cardrender）
    work\\ef27-base\\tool-paths.json             cue4parse / ffmpeg 路径配置（默认指向发行清单路径）
    work\\ef27-add-card\\使用说明模板.txt       UTF-8 说明（改路径改这里）
    work\\ef27-add-card\\打开加卡器.cmd         UTF-8+CRLF，打包时补成 app\\ 版本
    _dist\\_build\\ef27-add-card-v1.0.0\\诊断.cmd  GBK+CRLF 的诊断脚本（本来就是 app\\ 布局）

注意：
    - 改的是 _dist 下的产物，不动工作副本；出包前按 ef27-add-card-release 的规矩先问用户。
    - 包内 addcard.py 的适配：CUE_KEY、_cue_key 顺序、_setup_render_env、tool-paths.json 路径覆盖、
      ROOT 探测（app\\ 比开发目录多一层）、启动根目录检查。
    - 两个 .cmd 的编码别混：诊断.cmd 是 **GBK**、启动器是 **UTF-8**，都要求 CRLF。
      写回时按各自原编码 encode，别用 UTF-8 统一（中文提示会变乱码）。
    - 打完包请删掉 app\\cache、app\\art-cache、app\\logs、app\\backups、settings.json 等运行时产物，再压 zip。
"""
import argparse
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
STUDIO = HERE.parents[2]
SRC = HERE
PKG = STUDIO / 'src' / 'shared' / 'base' / 'card-render' / 'cardrender'
README = SRC / '使用说明模板.txt'
LAUNCHER = SRC / '打开加卡器.cmd'


def tool_paths():
    if str(PKG.parent) not in sys.path:
        sys.path.insert(0, str(PKG.parent))
    from cardrender import cue_env
    return cue_env
DIAG_BUILD = STUDIO / 'dist' / '_build' / 'ef27-add-card-v1.0.0' / '诊断.cmd'
DIAG_OLD = STUDIO / 'dist' / 'ef27-add-card-v1.5' / '诊断.cmd'
OUT = STUDIO / 'dist' / 'ef27-add-card-v1.11'
ZIP = STUDIO / 'dist' / 'efb27养成版V3--加卡器v1.11.zip'

VERSION = '1.11'
CUE_KEY = "4552D45005DFE94964893F4925EC747D3D591401E060ED8B3D58BE5721C81295"

# 程序与数据：全部进 app\（HERE = app\，addcard.py 里所有 HERE 相对文件都跟着走）
APP_FILES = ('addcard.py', 'addcard_ui.py', 'card-index.dat', 'card-type-codes.json',
             'club-zh-extra.json', 'league-zh.json', 'showtime-designs.json', 'workshop_art.py')


def write_launcher(out):
    """启动器：源文件是 UTF-8/LF，出包统一成 **GBK + CRLF**（cmd 按 ANSI 读，和 诊断.cmd 保持一致）。"""
    t = LAUNCHER.read_bytes().decode('utf-8')
    t = t.replace('\r\n', '\n').replace('\n', '\r\n')
    if '%~dp0app\\addcard.py' not in t:
        raise SystemExit('启动器里没有 app\\addcard.py 分支（打开加卡器.cmd 改过？）')
    try:
        data = t.encode('gbk')
    except UnicodeEncodeError as exc:
        raise SystemExit('启动器里有 GBK 编不出的字符：%s' % exc)
    (out / '打开加卡器.cmd').write_bytes(data)


def write_diag(out):
    """诊断.cmd：GBK + CRLF，要求本身就是 app\\ 布局。"""
    if DIAG_BUILD.is_file():
        t = DIAG_BUILD.read_bytes().decode('gbk')
    elif DIAG_OLD.is_file():
        # 兜底：v1.5 包里那份是去掉 app\ 的，按行补回去
        t = DIAG_OLD.read_bytes().decode('gbk')
        t = t.replace('set "APP=%~dp0addcard.py"', 'set "APP=%~dp0app\\addcard.py"')
        t = t.replace('set "HINT=%~dp0root-path.txt"', 'set "HINT=%~dp0app\\root-path.txt"')
        t = t.replace('set "LOGDIR=%~dp0logs"', 'set "LOGDIR=%~dp0app\\logs"')
        t = t.replace('logs\\launcher.log', 'app\\logs\\launcher.log')
        t = t.replace('logs\\crash.log', 'app\\logs\\crash.log')
    else:
        t = r'''@echo off
setlocal
cd /d "%~dp0"
set "APP=%~dp0app\addcard.py"
set "PY="
for %%D in ("%~dp0" "%~dp0.." "%~dp0..\.." "%~dp0..\..\.." "%~dp0..\..\..\.." "%~dp0..\..\..\..\.." "%~dp0..\..\..\..\..\..") do if not defined PY if exist "%%~fD\python\python.exe" set "PY=%%~fD\python\python.exe"
if not defined PY if exist "python\python.exe" set "PY=%~dp0python\python.exe"
if not defined PY (
  echo 找不到养成版 Python，请把工具文件夹放在游戏目录 work 下。
  pause
  exit /b 1
)
echo 使用 Python: %PY%
echo 启动加卡器并保留错误输出...
"%PY%" -B "%APP%"
echo.
echo 程序已退出，错误信息如有会显示在上方。
pause
'''
    t = t.replace('未记录根目录，启动后会弹目录选择框',
                  '未记录根目录（本版会在 6 层内自动找，找不到再弹窗让你选）')
    if 'app\\addcard.py' not in t:
        raise SystemExit('诊断.cmd 不是 app\\ 布局（源文件改过？）')

    # 6 层内找 python（和启动器 / 主程序保持一致）
    old_loop = '  for %%D in ("%~dp0.." "%~dp0..\\.." "%~dp0..\\..\\..") do ('
    new_loop = ('  for %%D in ("%~dp0" "%~dp0.." "%~dp0..\\.." "%~dp0..\\..\\.." '
                '"%~dp0..\\..\\..\\.." "%~dp0..\\..\\..\\..\\.." "%~dp0..\\..\\..\\..\\..\\..") do (')
    if old_loop in t:
        t = t.replace(old_loop, new_loop, 1)
    else:
        print('WARN: 诊断.cmd 里没找到 3 层 python 搜索，跳过 6 层改造')

    # 弹窗选到目录时把路径也记进 root-path.txt（主程序会读）
    old_pick = ('if defined PICKED if exist "!PICKED!\\python\\python.exe" '
                'set "PY=!PICKED!\\python\\python.exe"')
    new_pick = ('if defined PICKED if exist "!PICKED!\\python\\python.exe" (\r\n'
                '    >"%HINT%" echo !PICKED!\r\n'
                '    set "PY=!PICKED!\\python\\python.exe"\r\n'
                ')')
    if old_pick in t:
        t = t.replace(old_pick, new_pick, 1)
    else:
        print('WARN: 诊断.cmd 里没找到「选目录」那行，跳过 root-path.txt 记录')

    t = t.replace('\r\n', '\n').replace('\n', '\r\n')
    (out / '诊断.cmd').write_bytes(t.encode('gbk'))


def patch_addcard(path):
    t = path.read_text('utf-8')
    if 'VERSION = "%s"' % VERSION not in t:
        raise SystemExit('addcard.py 的 VERSION 不是 %s（先升版本号再打包）' % VERSION)

    t = re.sub(r'^CUE_KEY = "[^"]*"', 'CUE_KEY = "%s"' % CUE_KEY, t, count=1, flags=re.M)
    if 'CUE_KEY = "%s"' % CUE_KEY not in t:
        raise SystemExit('CUE_KEY 占位行没找到/没替换（addcard.py 改过？）')

    # 1) 根目录探测：**不再打补丁**——`_pick_root()` 已写在源码里
    #    （环境变量 → root-path.txt → 6 层内自动找存档 → 弹窗让用户选），开发目录和 app\ 布局同一套逻辑

    # 2) cue4parse / ffmpeg resolve from the game-root tool-paths.json.

    # 3) 主手册不随包
    t = t.replace(
        'MASTER_SKILL = STUDIO / ".dsh" / "skills" / "ef27-growth-modding" / "SKILL.md"',
        'MASTER_SKILL = Path(os.environ.get("EF27_ADD_CARD_SKILL") or (HERE / "no-skill.md"))', 1)

    old_rm = '''    if _redraw is None:
        import sys as _sys
        pkg = str(STUDIO / "src" / "shared" / "base" / "card-render")
        if pkg not in _sys.path:
            _sys.path.insert(0, pkg)'''
    new_rm = '''    if _redraw is None:
        import sys as _sys
        _setup_render_env()
        pkg = str(HERE / "cardrender") if (HERE / "cardrender").is_dir() else str(STUDIO / "src" / "shared" / "base" / "card-render")
        if pkg not in _sys.path:
            _sys.path.insert(0, pkg)'''
    if old_rm not in t:
        raise SystemExit('redraw_modules 块没匹配到（addcard.py 改过？）')
    t = t.replace(old_rm, new_rm, 1)

    setup = '''def _setup_render_env():
    """包里把渲染库缓存路径指到自己目录；工具从游戏环境解析。"""
    here = str(HERE)
    os.environ.setdefault("EF27_CARD_KEY", CUE_KEY)
    # 渲染库的 ROOT 默认按仓库布局推（cardrender 往上 2 层）；包里指到游戏根，
    # 否则 cue4parse 的 -i <ROOT>/game 会指向包目录（v1.6 包高精度预览静默失败的原因）。
    os.environ.setdefault("EF27_GAME_ROOT", str(ROOT))
    os.environ.setdefault("EF27_CARD_ORIG", str(HERE / "cache" / "orig-cache"))
    os.environ.setdefault("EF27_CARD_EMBLEMS", str(HERE / "cache" / "emblems"))
    os.environ.setdefault("EF27_CARD_ANIM", str(HERE / "cache" / "anim-cache"))
    os.environ.setdefault("EF27_CARD_ART_CACHE", str(HERE / "art-cache"))


_setup_render_env()


def redraw_modules():'''
    t = t.replace('def redraw_modules():', setup, 1)

    # 4) 启动前确认找得到存档
    check = '''if __name__ == "__main__":
    if not (ROOT / "data" / "gateway" / "my-team.sqlite3").is_file():
        print("找不到存档 data\\\\gateway\\\\my-team.sqlite3")
        print("请设置 root-path.txt 指向游戏根目录，或把本工具放到游戏目录的 work 下再启动。")
        print("当前推断的游戏目录：%s" % ROOT)
        input("按回车退出…")
        raise SystemExit(2)'''.replace('@VER@', VERSION)
    t = t.replace('if __name__ == "__main__":', check, 1)
    path.write_text(t, 'utf-8')


def build(out):
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    app = out / 'app'
    app.mkdir()

    for name in APP_FILES:
        shutil.copy2(SRC / name, app / name)
    paths = tool_paths()
    cue_exe = paths.cue_exe()
    if not cue_exe.is_file():
        raise SystemExit('tool-paths.json 指向的 cue4parse.exe 不存在：%s' % cue_exe)

    # 渲染库整目录，但**不带运行时缓存**（nations = 国旗缓存，render.py 会自己建）
    shutil.copytree(PKG, app / 'cardrender',
                    ignore=shutil.ignore_patterns('nations', 'orig-cache', 'emblems',
                                                  'anim-cache', '_shared', '_miss.json',
                                                  '_empty.json', '__pycache__'))

    ffmpeg = Path(paths.ffmpeg())
    if not ffmpeg.is_file():
        raise SystemExit('tool-paths.json 指向的 ffmpeg.exe 不存在：%s' % ffmpeg)

    write_launcher(out)
    write_diag(out)
    (out / '使用说明.txt').write_bytes(README.read_bytes())
    # 根目录运行截图：沿用上一版的（v1.9.6 起要求）
    prev = STUDIO / 'dist' / 'ef27-add-card-v1.9.7'
    for shot in ('运行截图1.png', '运行截图2.png'):
        if (prev / shot).is_file():
            shutil.copy2(prev / shot, out / shot)

    patch_addcard(app / 'addcard.py')

    # 运行时产物一律清空（它们在 app\ 里）
    for d in ('cache', 'art-cache', 'logs', 'backups'):
        if (app / d).exists():
            shutil.rmtree(app / d)
    for f in ('settings.json', 'club-edits.json', 'root-path.txt'):
        if (app / f).exists():
            (app / f).unlink()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dir-only', action='store_true')
    ap.add_argument('--out', help='只出到指定目录（默认 _dist\\ef27-add-card-v1.8）')
    ap.add_argument('--zip', default=str(ZIP))
    args = ap.parse_args()
    out = Path(args.out) if args.out else OUT
    build(out)
    files = sum(1 for _ in out.rglob('*') if _.is_file())
    size = sum(_.stat().st_size for _ in out.rglob('*') if _.is_file())
    print('built %s : %d files / %.1f MB' % (out, files, size / 1048576))
    if args.dir_only:
        return
    target = Path(args.zip)
    if target.exists():
        target.unlink()
    shutil.make_archive(str(target.with_suffix('')), 'zip', out.parent, out.name)
    print('zip %s : %.1f MB' % (target, target.stat().st_size / 1048576))


if __name__ == '__main__':
    main()
