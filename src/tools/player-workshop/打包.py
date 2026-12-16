# -*- coding: utf-8 -*-
r"""打「球员工坊」发行包（GUI + CLI）。

产物：
    dist\ef27-player-workshop-v<版本>\
    dist\ef27-player-workshop-v<版本>.zip

包内自带 card-render、mod-pack（含 templates/templates_v3、retoc.exe）、
movie-pack 所需 py 和 base/libs；存档/CPK 仍从游戏环境读取。
用户数据（app\data\components 里的自制卡、app\data\lab\state.json、root-path.txt）
和运行缓存不进入发行包。
"""
import argparse
import shutil
import zipfile
from pathlib import Path

VERSION = '0.13'

HERE = Path(__file__).resolve().parent
STUDIO = HERE.parents[2]
BASE = STUDIO / 'src' / 'shared' / 'base'
DIST = STUDIO / 'dist' / ('ef27-player-workshop-v%s' % VERSION)
ZIP = STUDIO / 'dist' / ('ef27-player-workshop-v%s.zip' % VERSION)

MOVIE_FILES = ('movielib.py', 'maker.py', 'moviepak.py', 'pc1000.py')
DOCS = ('README.md', '技术路线.md', '参数映射与OVR.md', 'Player.bin字段.md')


def _ignore_common(dirpath, names):
    ignored = set()
    for name in names:
        if (name in ('__pycache__', '_tmp', '.tmp', 'root-path.txt')
                or name.endswith(('.pyc', '.pyo'))
                or '.bak' in name):
            ignored.add(name)
    return ignored


def _ignore_app(dirpath, names):
    ignored = _ignore_common(dirpath, names)
    rel = Path(dirpath).relative_to(HERE / 'app').as_posix()
    if rel == 'data/components':
        # 保留空目录；自制卡组件属于用户数据，不随发行包。
        ignored.update(names)
    elif rel == 'data/lab' and 'state.json' in names:
        ignored.add('state.json')
    return ignored


def _ignore_render(dirpath, names):
    ignored = _ignore_common(dirpath, names)
    for name in names:
        if name in ('nations', 'orig-cache', 'emblems', 'anim-cache', '_shared',
                    '_miss.json', '_empty.json', 'anim-still', 'raw', 'PesConsole'):
            ignored.add(name)
    return ignored


def build(out_dir, zip_path, *, zip_too=True):
    out = Path(out_dir)
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)

    shutil.copytree(HERE / 'app', out / 'app', ignore=_ignore_app)
    # 用户自制卡组件目录保留为空，避免把本机卡带进发行包。
    (out / 'app' / 'data' / 'components').mkdir(parents=True, exist_ok=True)

    shared = out / 'src' / 'shared' / 'base'
    shared.mkdir(parents=True, exist_ok=True)
    shutil.copytree(BASE / 'card-render' / 'cardrender',
                    shared / 'card-render' / 'cardrender', ignore=_ignore_render)
    for name in ('modpack', 'templates', 'templates_v3'):
        shutil.copytree(BASE / 'mod-pack' / name, shared / 'mod-pack' / name,
                        ignore=_ignore_common)
    retoc = BASE / 'bin' / 'retoc' / 'retoc.exe'
    if not retoc.is_file():
        raise SystemExit('缺少 retoc.exe：%s' % retoc)
    (shared / 'bin' / 'retoc').mkdir(parents=True, exist_ok=True)
    shutil.copy2(retoc, shared / 'bin' / 'retoc' / 'retoc.exe')

    movie = shared / 'movie-pack'
    movie.mkdir(parents=True, exist_ok=True)
    for name in MOVIE_FILES:
        src = BASE / 'movie-pack' / name
        if not src.is_file():
            raise SystemExit('缺少 movie-pack 文件：%s' % src)
        shutil.copy2(src, movie / name)
    (movie / '_data' / 'exports').mkdir(parents=True, exist_ok=True)

    libs = shared / 'libs'
    libs.mkdir(parents=True, exist_ok=True)
    for src in sorted((BASE / 'libs').glob('*.py')):
        shutil.copy2(src, libs / src.name)
    shutil.copy2(BASE / 'libs' / 'save-backup.json', libs / 'save-backup.json')
    shutil.copy2(BASE / 'tool-paths.json', shared / 'tool-paths.json')

    for name in ('打开球员工坊.cmd', '工坊CLI.cmd'):
        shutil.copy2(HERE / name, out / name)
    for name in DOCS:
        src = HERE / name
        if src.is_file():
            shutil.copy2(src, out / name)

    # 自检：用户数据不能混进发行包。
    if any((out / 'app' / 'data' / 'components').glob('*')):
        raise SystemExit('发行包含有自制卡组件，拒绝继续')
    if (out / 'app' / 'data' / 'lab' / 'state.json').exists():
        raise SystemExit('发行包含有 app/data/lab/state.json，拒绝继续')

    files = sum(1 for p in out.rglob('*') if p.is_file())
    size = sum(p.stat().st_size for p in out.rglob('*') if p.is_file())
    print('目录：%s  %d 个文件 %.1f MB' % (out, files, size / 1024 / 1024))
    if zip_too:
        target = Path(zip_path)
        if target.exists():
            target.unlink()
        with zipfile.ZipFile(target, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
            for p in sorted(out.rglob('*')):
                if p.is_file():
                    zf.write(p, Path(out.name) / p.relative_to(out))
        print('zip ：%s  %.1f MB' % (target, target.stat().st_size / 1024 / 1024))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dir-only', action='store_true', help='只出目录，不压 zip')
    ap.add_argument('--out', help='只出到指定目录（默认 dist\\ef27-player-workshop-v%s）' % VERSION)
    ap.add_argument('--zip', default=str(ZIP))
    args = ap.parse_args()
    build(Path(args.out) if args.out else DIST, args.zip, zip_too=not args.dir_only)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
