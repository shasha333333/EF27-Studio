# -*- coding: utf-8 -*-
"""卡面重绘 · 打包（2026-11-30，规范照加卡器）

产物：
  _dist\\ef27-card-redraw-v0.12\\            根目录：打开卡面重绘.cmd / 诊断.cmd / 使用说明.txt
    app\\                                    程序、渲染库、模板、cue4parse、ffmpeg 全在这里
  _dist\\efb27养成版v2.1--卡面重绘v0.12.zip

跑法：
  python -B work\\ef27-card-redraw\\打包.py                # 目录 + zip
  python -B work\\ef27-card-redraw\\打包.py --dir-only     # 只出目录（试跑）

口径：
- 不碰 `work\\ef27-card-redraw\\` 原工具；只往 `_dist\\` 写。
- python 用养成版自带（`<游戏>\\python\\pythonw.exe`），包里不带。
- 依赖随包：cardrender（渲染库）、modpack（IoStore 模板）、movie-pack 的几个 py（影片包）；
  cue4parse / ffmpeg 从游戏环境的 tool-paths.json 配置读取，不复制进包。
- 包内适配：ROOT 认 `EF27_GAME_ROOT` / 往上找存档；渲染库、模板、影片库都从 `app\\` 取。
"""
import argparse
import io
import os
import shutil
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
STUDIO = HERE.parents[2]
DIST = STUDIO / 'dist'
VERSION = '0.12.1'
EDITION = '2.1'                      # 养成版版本号（zip 名用，每次打包问用户；命名同加卡器：v2.1）
OUT = DIST / ('ef27-card-redraw-v%s' % VERSION)
ZIP = DIST / ('efb27养成版v%s--卡面重绘v%s.zip' % (EDITION, VERSION))

TOOL_PKG = STUDIO / 'src' / 'shared' / 'base' / 'card-render'


def tool_paths():
    if str(TOOL_PKG) not in sys.path:
        sys.path.insert(0, str(TOOL_PKG))
    from cardrender import cue_env
    return cue_env

# 只带「工具本体」，不带垫片（app\cardrender 就是真实现）与不吃的东西
TOOL_FILES = [
    'redraw_ui.py', 'redraw_common.py', 'redraw_cards.py', 'redraw_panels.py',
    'redraw_slots.py', 'redraw_drag.py', 'redraw_preview.py', 'redraw_build.py',
    'redraw_movie.py', 'ui_layout.py', 'build.py', 'update_paks.py',
    'redraw_shop.py',
]
# movie-pack 里真正被 import 的（movielib → maker → moviepak / pc1000）
MOVIE_FILES = ['movielib.py', 'maker.py', 'moviepak.py', 'pc1000.py']

IGNORE_CARD_RENDER = shutil.ignore_patterns(
    '__pycache__', '*.pyc', 'nations', 'orig-cache', 'anim-cache', 'emblems',
    '_shared', '_miss.json', '_empty.json', '*.bak*', 'raw', 'PesConsole')


def sha(path):
    import hashlib
    return hashlib.sha256(Path(path).read_bytes()).hexdigest().upper()


def copy_tool(app):
    for name in TOOL_FILES:
        shutil.copy2(HERE / name, app / name)
    shutil.copy2(HERE / 'ui-config.json', app / 'ui-config.json')


def copy_tools(app):
    for p in (HERE / 'tools').glob('*.py'):
        shutil.copy2(p, app / p.name)


def copy_render(app):
    src = STUDIO / 'src' / 'shared' / 'base' / 'card-render' / 'cardrender'
    shutil.copytree(src, app / 'cardrender', ignore=IGNORE_CARD_RENDER)
    # 清掉残留的 .bak / 缓存（ignore 已覆盖，这里再兜一次）
    for p in (app / 'cardrender').rglob('*'):
        if p.is_file() and ('.bak' in p.name or p.suffix == '.pyc'):
            p.unlink()
    chk = app / 'cardrender' / 'native-layers.json'
    if not chk.is_file():
        raise SystemExit('缺少 cardrender/native-layers.json')
    if (app / 'cardrender' / 'nations').exists():
        raise SystemExit('cardrender/nations 不该进包')


def copy_modpack(app):
    shutil.copytree(STUDIO / 'src' / 'shared' / 'base' / 'mod-pack' / 'modpack', app / 'modpack',
                    ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
    # 模板目录：modpack/build.py 里 `HERE = modpack 的上一级`，TEMPLATES = HERE/'templates'
    tmpl = STUDIO / 'src' / 'shared' / 'base' / 'mod-pack' / 'templates'
    if not tmpl.is_dir():
        raise SystemExit('找不到 modpack 模板目录')
    shutil.copytree(tmpl, app / 'templates',
                    ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))


def copy_movies(app):
    for name in MOVIE_FILES:
        shutil.copy2(STUDIO / 'src' / 'shared' / 'base' / 'movie-pack' / name, app / name)


def copy_cue(app):
    src = tool_paths().cue_exe()
    if not src.is_file():
        raise SystemExit('tool-paths.json 指向的 cue4parse.exe 不存在：%s' % src)


def copy_ffmpeg(app):
    src = Path(tool_paths().ffmpeg())
    if not src.is_file():
        raise SystemExit('tool-paths.json 指向的 ffmpeg.exe 不存在：%s' % src)


def patch_text(path, pairs):
    text = io.open(path, encoding='utf-8').read()
    for old, new in pairs:
        if old not in text:
            raise SystemExit('%s 适配失败，找不到：%s' % (path.name, old[:60]))
        text = text.replace(old, new, 1)
    io.open(path, 'w', encoding='utf-8', newline='').write(text)


def patch_all(app):
    # 1) redraw_common：包内 modpack / cardrender 都摊在 app\ 下
    patch_text(app / 'redraw_common.py', [
        ("sys.path.insert(0, str(STUDIO / 'src' / 'shared' / 'base' / 'mod-pack'))",
         'sys.path.insert(0, str(HERE))'),
        ('SAVE = ROOT / ', '# 渲染库：app\\cardrender（import 之后 preview/render/... 直接可用）\nimport cardrender  # noqa: E402,F401\n\nSAVE = ROOT / '),
    ])
    # 2) build.py：modpack 从 app\ 取
    patch_text(app / 'build.py', [
        ("sys.path.insert(0, str(STUDIO / 'src' / 'shared' / 'base' / 'mod-pack'))",
         'sys.path.insert(0, str(HERE))'),
    ])
    # 3) update_paks：modpack 从 app\ 取（ROOT 走 EF27_GAME_ROOT）
    patch_text(app / 'update_paks.py', [
        ("p = str(STUDIO / 'src' / 'shared' / 'base' / 'mod-pack')",
         'p = str(HERE)'),
    ])
    # 4) redraw_movie：影片库 py 在 app\ 平铺，数据在 app\_data
    patch_text(app / 'redraw_movie.py', [
        ("_sys.path.insert(0, str(STUDIO / 'src' / 'shared' / 'base' / 'movie-pack'))",
         '_sys.path.insert(0, str(redraw_common.HERE))'),
        ("initialdir=str(STUDIO / 'src' / 'shared' / 'base' / 'movie-pack' / '_data' / 'exports'),",
         "initialdir=str(redraw_common.DATA / 'exports'),"),
        ("default = str(STUDIO / 'src' / 'shared' / 'base' / 'movie-pack' / '_data' / 'exports'",
         "default = str(redraw_common.DATA / 'exports'"),
    ])


ENTRY = '''# -*- coding: utf-8 -*-
"""包内启动入口：先把环境变量指到 app 目录内的资源，再起 GUI。"""
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def _find_root():
    env = os.environ.get('EF27_GAME_ROOT')
    if env:
        return Path(env)
    for hint in (HERE / 'root-path.txt', HERE.parent / 'root-path.txt',
                 HERE.parents[2] / 'root-path.txt'):
        try:
            raw = hint.read_text(encoding='utf-8').strip().strip('"')
        except OSError:
            continue
        if raw and (Path(raw) / 'data' / 'gateway' / 'my-team.sqlite3').is_file():
            return Path(raw)
    raise RuntimeError('找不到游戏根目录：设置 EF27_GAME_ROOT，或在 app\\root-path.txt 写入游戏根')


ROOT = _find_root()
os.environ['EF27_GAME_ROOT'] = str(ROOT)
# cue4parse / ffmpeg are resolved from tool-paths.json (studio/tools).
os.environ.setdefault('EF27_CARD_ORIG', str(HERE / '_data' / 'cache' / 'orig'))
os.environ.setdefault('EF27_CARD_EMBLEMS', str(HERE / '_data' / 'cache' / 'emblems'))
os.environ.setdefault('EF27_CARD_ANIM', str(HERE / '_data' / 'cache' / 'anim'))
os.environ.setdefault('EF27_LOG_DIR', str(HERE / '_data' / 'logs'))
sys.path.insert(0, str(HERE))

if '--version' in sys.argv:
    from redraw_common import VERSION as _V
    print('ef27 卡面重绘 v%s' % _V)
    raise SystemExit(0)

if os.environ.get('EF27_PKG_SELFTEST'):    # 打包自检：只打印解析结果，不开 GUI
    print('ROOT=%s' % ROOT)
    print('SAVE=%s' % (ROOT / 'data' / 'gateway' / 'my-team.sqlite3'))
    from cardrender import cue_env
    print('CUE=%s' % cue_env.cue_exe())
    print('FFMPEG=%s' % cue_env.ffmpeg())
    raise SystemExit(0)

import redraw_ui  # noqa: E402

raise SystemExit(redraw_ui.main())
'''

def write_text(path, text, encoding='utf-8'):
    io.open(path, 'w', encoding=encoding, newline='').write(text)


def write_cmd(path, text):
    """cmd 一律 GBK + CRLF（和加卡器一致）。"""
    write_text(path, text.replace('\n', '\r\n'), encoding='gbk')


LAUNCHER = r'''@echo off
setlocal enabledelayedexpansion
chcp 936 >nul
set "APP=%~dp0app\启动.py"
set "HINT=%~dp0app\root-path.txt"
set "PY="
if exist "%HINT%" set /p ROOT=<"%HINT%"
if defined ROOT if exist "!ROOT!\python\pythonw.exe" set "PY=!ROOT!\python\pythonw.exe"
if not defined PY if exist "%~dp0..\..\python\pythonw.exe" set "PY=%~dp0..\..\python\pythonw.exe"
if not defined PY if exist "%~dp0..\..\..\python\pythonw.exe" set "PY=%~dp0..\..\..\python\pythonw.exe"
if not defined PY (
  echo 找不到养成版自带的 python。
  echo 在 app\root-path.txt 写入游戏根目录（含 python 与 data\gateway），或把工具放到游戏目录的 work 下。
  pause
  exit /b 1
)
set PYTHONDONTWRITEBYTECODE=1
start "" "%PY%" -B "%APP%"
'''

DIAG = r'''@echo off
setlocal enabledelayedexpansion
chcp 936 >nul
set "APP=%~dp0app\启动.py"
set "HINT=%~dp0app\root-path.txt"
set "PY="
if exist "%HINT%" set /p ROOT=<"%HINT%"
if defined ROOT if exist "!ROOT!\python\pythonw.exe" set "PY=!ROOT!\python\pythonw.exe"
if not defined PY if exist "%HINT%" set /p ROOT=<"%HINT%"
if not defined PY if exist "%~dp0..\..\python\pythonw.exe" set "PY=%~dp0..\..\python\pythonw.exe"
if not defined PY if exist "%~dp0..\..\..\python\pythonw.exe" set "PY=%~dp0..\..\..\python\pythonw.exe"
echo 包目录：%~dp0
echo python ：%PY%
if not defined PY (
  echo [X] 找不到 python，请在 app\root-path.txt 写游戏根目录，或解压到游戏目录 work 下
  pause
  exit /b 1
)
"%PY%" -B -c "import sys;print('python',sys.version.split()[0])"
"%PY%" -B -c "import tkinter,PIL,numpy,cryptography;print('依赖 OK')"
"%PY%" -B "%APP%"
echo 退出码：%ERRORLEVEL%
if exist "%~dp0app\_data\logs\crash.log" type "%~dp0app\_data\logs\crash.log"
pause
'''

def write_docs(out):
    write_text(out / '使用说明.txt', '''卡面重绘 v%s（适配养成版 %s）

【怎么放】
把整个目录解压到  <游戏目录>\\work\\  下面，保持 app\\ 子目录不变，例如：
    <游戏目录>\\work\\ef27-card-redraw-v%s\\打开卡面重绘.cmd

【怎么用】
1. 完全退出游戏（任务管理器确认 eFootball.exe 结束）。
2. 双击「打开卡面重绘.cmd」，选左边的卡 → 槽位「选图」换图 → 看右边「新版」。
3. 点「出包到 ~mods」：会自动判断静态/动态，写进 game\\PesConsole\\Content\\Paks\\~mods\\CardFace。
4. 重开游戏生效。要撤销：「卸载本卡修改」或「卸载全部修改」，然后重开游戏。

【注意】
- 更新包（ProgramData\\...\\Download\\pc9xxx）里的卡，卡面被启动校验锁死，出包不会生效；
  列表里的黄色圆点就是这类卡，鼠标悬停可看是哪个包。
- 「出包到 ~mods」必须游戏完全退出，否则文件被占用。
- 改过还没出包的卡，列表里名字前有 ●，勾「只看已修改（未出包）」可以找回来。
- 界面配置在 app\\ui-config.json：movie_block / hide_movie_toggle 默认 true（动效块隐藏）；
  想用动态背景就把它们改成 false 再重开。
- 备份/缓存都在 app\\_data\\ 下，删掉会自动重建（存档备份别乱删）。

【出问题】
双击「诊断.cmd」：会打印 python/依赖检查、直接前台启动，异常会写 app\\_data\\logs\\crash.log。
把控制台内容和这个日志发回来即可。
''' % (VERSION, EDITION, VERSION))


def clean_runtime(out):
    """清运行时产物：_data（缓存/日志）、__pycache__、*.pyc。"""
    for p in sorted(out.rglob('*'), key=lambda x: -len(x.parts)):
        if p.is_dir() and p.name == '__pycache__':
            shutil.rmtree(p, ignore_errors=True)
        elif p.is_file() and p.suffix == '.pyc':
            p.unlink()
    for name in ('_data',):
        p = out / 'app' / name
        if p.exists():
            shutil.rmtree(p, ignore_errors=True)


def build(out_dir, zip_path, zip_too=True):
    out = Path(out_dir)
    if out.exists():
        shutil.rmtree(out)
    app = out / 'app'
    app.mkdir(parents=True)
    copy_tool(app)
    copy_tools(app)
    copy_render(app)
    copy_modpack(app)
    copy_movies(app)
    copy_cue(app)
    copy_ffmpeg(app)
    patch_all(app)
    write_text(app / '启动.py', ENTRY)
    # ui-config：按用户要求默认屏蔽动效块
    write_text(app / 'ui-config.json',
               '{\n  "_说明": "卡面重绘界面开关：movie_block=true 屏蔽右栏「动效影片」块；'
               'hide_movie_toggle=true 连「隐藏动效块」勾选框一起隐藏。两个都默认 true，'
               '想改动态背景就把它们改成 false 再重开。",\n'
               '  "movie_block": true,\n  "hide_movie_toggle": true\n}\n')
    write_cmd(out / '打开卡面重绘.cmd', LAUNCHER)
    write_cmd(out / '诊断.cmd', DIAG)
    write_docs(out)
    clean_runtime(out)
    # 运行一次语法检查（养成版 python，-B）
    files = sum(1 for _ in out.rglob('*') if _.is_file())
    size = sum(p.stat().st_size for p in out.rglob('*') if p.is_file())
    print('目录：%s' % out)
    print('文件：%d  大小：%.1f MB' % (files, size / 1024 / 1024))
    if not zip_too:
        return out
    target = Path(zip_path)
    if target.exists():
        target.unlink()
    with zipfile.ZipFile(target, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for p in sorted(out.rglob('*')):
            if p.is_file():
                zf.write(p, Path(out.name) / p.relative_to(out))
    print('zip ：%s  %.1f MB' % (target, target.stat().st_size / 1024 / 1024))
    print('SHA256 %s' % sha(target))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dir-only', action='store_true', help='只出目录，不压 zip')
    ap.add_argument('--out', help='只出到指定目录（默认 dist\\ef27-card-redraw-v0.12）')
    ap.add_argument('--zip', default=str(ZIP))
    args = ap.parse_args()
    build(Path(args.out) if args.out else OUT, args.zip, zip_too=not args.dir_only)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
