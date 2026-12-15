# -*- coding: utf-8 -*-
"""给自制卡号复制一份 3D 脸模（RealFace），打成 ~mods 的 IoStore 包。

原理（2026-12-12 实测）：
  游戏按 (person, 版本组, agent) 拼资源名去 pak 里查：
      PesConsole/Content/Assets/character/RealFace/SK_<person><ep00|ep01>v<agent>_Face.uasset
  官方脸在 game/pak/pc3600_console_win.utoc（加密，retoc+AES 读），
  工坊脸在 ~mods/PCWorkshop_Models_P.utoc（未加密，modpack Container 读）。
  复制同人的一份脸 → rename_package 改名 → write_container 打包；
  包存储表的 imports 必须保留（骨骼网格 13 个，从 uasset 的 /Game/ 名字推导）。

用法：
  python -B work\\ef27-base\\libs\\facemodel.py --card <新卡号> [--from <同人卡号>]
        [--group ep00|ep01|lg00] [--out <~mods 目录>] [--name Xxx_P] [--dry-run] [--force]
"""
import argparse
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
STUDIO = HERE.parents[3]                        # 开发树：EF27-Studio
def _game_root():
    env = os.environ.get('EF27_GAME_ROOT')
    if env:
        return Path(env)
    try:
        raw = (STUDIO / 'root-path.txt').read_text(encoding='utf-8').strip().strip('"')
    except OSError:
        raw = ''
    if raw:
        return Path(raw)
    raise RuntimeError('找不到游戏根目录：设置 EF27_GAME_ROOT 或在 Studio 根目录写 root-path.txt')
ROOT = _game_root()
sys.path.insert(0, str(HERE.parent / 'mod-pack'))

from modpack.iostore import Container, write_container  # noqa: E402
from modpack.uasset import package_header, package_id, package_names, rename_package  # noqa: E402

WORKSHOP = ROOT / 'game' / 'PesConsole' / 'Content' / 'Paks' / '~mods'
WORKSHOP_MODELS = WORKSHOP / 'PCWorkshop_Models_P.utoc'
BASE_PAKS = ROOT / 'game' / 'pak'
BASE_FACE_PAK = BASE_PAKS / 'pc3600_console_win.utoc'
MODS = WORKSHOP
STUB = HERE.parent / 'mod-pack' / 'templates' / 'stub.pak'
STUB_V3 = HERE.parent / 'mod-pack' / 'templates_v3' / 'stub.pak'
RETOC = HERE.parent / 'bin' / 'retoc' / 'retoc.exe'
AES_KEY = '0x4552D45005DFE94964893F4925EC747D3D591401E060ED8B3D58BE5721C81295'
ASSET_NAME = re.compile(r'^SK_(\d+)(ep\d{2}|lg\d{2})v(\d+)_Face$')
FACE_DIR = 'PesConsole/Content/Assets/character/RealFace/'
PACKAGE_DIR = '/Game/Assets/character/RealFace/'


def split_card(card_id):
    card_id = int(card_id)
    return {'style': (card_id >> 40) & 0xFF, 'agent': (card_id >> 28) & 0xFFF,
            'person': card_id & 0xFFFFFFF}


def group_for(style):
    return {0x50: 'ep00', 0x51: 'ep01'}.get(int(style) & 0xFF)


def face_name(person, group, agent):
    return 'SK_%d%sv%04d_Face' % (int(person), group, int(agent))


def existing_target(name):
    """目标资源是否已经存在（工坊包或官方包）。"""
    if WORKSHOP_MODELS.is_file():
        c = Container(WORKSHOP_MODELS)
        return any(p.endswith('/' + name + '.uasset') for p in c.paths)
    return False


def find_workshop(person, group):
    if not WORKSHOP_MODELS.is_file():
        return []
    c = Container(WORKSHOP_MODELS)
    out = []
    for path, idx in c.paths.items():
        base = path.rsplit('/', 1)[-1]
        m = ASSET_NAME.match(base[:-7] if base.endswith('.uasset') else base)
        if not m or int(m.group(1)) != int(person):
            continue
        out.append((path, idx, m.group(2), int(m.group(3))))
    out.sort(key=lambda item: (item[2] != group, item[3]))
    return out


def _retoc(args):
    proc = subprocess.run([str(RETOC), '--aes-key', AES_KEY] + args,
                          capture_output=True, text=True, encoding='utf-8', errors='replace')
    if proc.returncode != 0:
        raise RuntimeError('retoc 失败：%s' % (proc.stderr or proc.stdout)[-400:])
    return proc.stdout


def _is_v3_face():
    try:
        meta = json.loads((ROOT / 'growth-update.json').read_text(encoding='utf-8-sig'))
        if str(meta.get('version') or '') == 'V3':
            return True
        steam = meta.get('steam') or []
        if steam and isinstance(steam[0], dict) and str(steam[0].get('version') or '').startswith('6.2'):
            return True
    except (OSError, ValueError):
        pass
    return (ROOT / 'studio' / 'tools' / 'asset-decoder' / 'eFootball-6.2.usmap').is_file()


def _link_or_copy(src, dst):
    src = Path(src); dst = Path(dst)
    try:
        os.link(str(src), str(dst))
    except OSError:
        shutil.copyfile(str(src), str(dst))


def _extract_legacy_face(container_path, stem):
    """Use a temp directory with global script-object container + source container.

    retoc only converts eFootball assets when the ScriptObjects container is available
    in the same input directory; a bare mod container fails to load script objects.
    """
    tmp_root = ROOT / '.tmp' / 'facemodel'
    tmp_root.mkdir(parents=True, exist_ok=True)
    in_dir = Path(tempfile.mkdtemp(prefix='v3in-', dir=str(tmp_root)))
    out_dir = Path(tempfile.mkdtemp(prefix='v3out-', dir=str(tmp_root)))
    try:
        for base in (BASE_PAKS / 'global_console_win', Path(container_path).with_suffix('')):
            for ext in ('.utoc', '.ucas', '.pak'):
                src = Path(str(base) + ext)
                if src.is_file():
                    _link_or_copy(src, in_dir / src.name)
        _retoc(['to-legacy', '--version', 'UE5_7', '--no-shaders', '-f', stem,
                str(in_dir), str(out_dir)])
        for uasset in sorted(out_dir.rglob('*.uasset')):
            if uasset.stem != stem:
                continue
            uexp = uasset.with_suffix('.uexp')
            if uexp.is_file():
                return uasset.read_bytes(), uexp.read_bytes()
        raise RuntimeError('retoc to-legacy 没有产出 %s' % stem)
    finally:
        shutil.rmtree(in_dir, ignore_errors=True)
        shutil.rmtree(out_dir, ignore_errors=True)


def _path_for_chunk(chunk_id, pak):
    text = _retoc(['list', '--path', str(pak)])
    for line in text.splitlines():
        parts = line.split()
        if len(parts) >= 4 and parts[1] == chunk_id:
            return parts[-1]
    raise RuntimeError('在 %s 里找不到 chunk %s' % (pak, chunk_id))


def _build_v3(card_id, source, target_name, out_dir=MODS, name=None, dry_run=False):
    from modpack import legacy_edit
    person = split_card(card_id)['person']
    if source[0] == 'workshop':
        src_label = source[1]
        src_container = WORKSHOP_MODELS
        src_path = source[1]
    elif source[0] == 'base':
        pak = Path(source[2]) if len(source) > 2 else BASE_FACE_PAK
        src_container = pak
        src_path = source[3] if len(source) > 3 else _path_for_chunk(source[1], pak)
        src_label = 'pc3600:%s' % source[1]
    else:
        raise RuntimeError('未知来源 %r' % (source,))
    stem = Path(str(src_path)).name[:-7] if str(src_path).endswith('.uasset') else Path(str(src_path)).name
    ub, ue = _extract_legacy_face(src_container, stem)
    package_name = PACKAGE_DIR + target_name
    new_ub, meta = legacy_edit.rename_legacy_package(ub, package_name)
    container_name = name or 'PCFace_%dv%04d_P' % (person, split_card(card_id)['agent'])
    if not re.fullmatch(r'[A-Za-z0-9_]+_P', container_name):
        raise RuntimeError('容器名只能用字母/数字/下划线并以 _P 结尾：%r' % container_name)
    result = {'status': 'dry-run' if dry_run else 'built', 'target': target_name,
              'container': container_name, 'source': src_label,
              'bytes': len(new_ub) + len(ue), 'imports': '-',
              'path': str(Path(out_dir) / (container_name + '.utoc'))}
    if dry_run:
        return result
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    tmp_in = Path(tempfile.mkdtemp(prefix='v3pairin-', dir=str(out)))
    tmp_out = Path(tempfile.mkdtemp(prefix='v3pairout-', dir=str(out)))
    try:
        rel = FACE_DIR + target_name + '.uasset'
        p = tmp_in / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(new_ub)
        p.with_suffix('.uexp').write_bytes(ue)
        out_utoc = tmp_out / (container_name + '.utoc')
        _retoc(['to-zen', '--version', 'UE5_7', str(tmp_in), str(out_utoc)])
        for ext in ('.pak', '.utoc', '.ucas'):
            src = out_utoc.with_suffix(ext)
            if not src.is_file():
                raise RuntimeError('retoc 输出不完整：%s' % src)
            os.replace(str(src), str(out / src.name))
        if STUB_V3.is_file():
            shutil.copyfile(str(STUB_V3), str(out / (container_name + '.pak')))
    finally:
        shutil.rmtree(tmp_in, ignore_errors=True)
        shutil.rmtree(tmp_out, ignore_errors=True)
    return result


def find_base(person, group, pak=BASE_FACE_PAK):
    """在官方容器里找同 person 的脸：返回 (路径, chunk_id, 组, agent)。"""
    if not pak.is_file():
        return None
    text = _retoc(['list', '--path', str(pak)])
    best = None
    for line in text.splitlines():
        parts = line.split()
        if len(parts) < 4 or not parts[-1].endswith('.uasset'):
            continue
        base = parts[-1].rsplit('/', 1)[-1][:-7]
        m = ASSET_NAME.match(base)
        if not m or int(m.group(1)) != int(person):
            continue
        item = (parts[-1], parts[1], m.group(2), int(m.group(3)))
        if item[2] == group:
            return item
        if best is None:
            best = item
    return best


def extract_base(chunk_id, pak=BASE_FACE_PAK):
    tmp = ROOT / '.tmp' / 'facemodel'
    tmp.mkdir(parents=True, exist_ok=True)
    dest = tmp / ('%s.uasset' % chunk_id)
    try:
        _retoc(['get', str(pak), chunk_id, str(dest)])
        return dest.read_bytes()
    finally:
        try:
            dest.unlink()
        except OSError:
            pass


def imports_of(raw, package_name):
    names = package_names(raw)
    wanted = [n for n in names if n.startswith('/Game/') and n != package_name]
    return [package_id(n) for n in dict.fromkeys(wanted)]


def build(card_id, source, target_name, out_dir=MODS, name=None, force=False, dry_run=False):
    """source: ('workshop', path) 或 ('base', chunk_id)。返回 dict。"""
    person = split_card(card_id)['person']
    if target_name is None:
        group = group_for(split_card(card_id)['style'])
        if not group:
            raise RuntimeError('这个设计段没有对应的脸版本组（目前支持 0500→ep00 / 0501→ep01）')
        target_name = face_name(person, group, split_card(card_id)['agent'])
    if existing_target(target_name) and not force:
        return {'status': 'exists', 'target': target_name}
    if _is_v3_face():
        return _build_v3(card_id, source, target_name, out_dir=out_dir, name=name, dry_run=dry_run)

    if source[0] == 'workshop':
        c = Container(WORKSHOP_MODELS)
        raw = c.read(source[1])
        src_label = source[1]
    elif source[0] == 'base':
        raw = extract_base(source[1], source[2] if len(source) > 2 else BASE_FACE_PAK)
        src_label = 'pc3600:%s' % source[1]
    else:
        raise RuntimeError('未知来源 %r' % (source,))

    package_name = PACKAGE_DIR + target_name
    new_raw, meta = rename_package(raw, package_name)
    meta['imports'] = imports_of(new_raw, package_name)
    container_name = name or 'PCFace_%dv%04d_P' % (person, split_card(card_id)['agent'])
    if not re.fullmatch(r'[A-Za-z0-9_]+_P', container_name):
        raise RuntimeError('容器名只能用字母/数字/下划线并以 _P 结尾：%r' % container_name)
    result = {'status': 'dry-run' if dry_run else 'built', 'target': target_name,
              'container': container_name, 'source': src_label,
              'bytes': len(new_raw), 'imports': len(meta['imports']),
              'path': str(Path(out_dir) / (container_name + '.utoc'))}
    if dry_run:
        return result

    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    utoc = out / (container_name + '.utoc')
    container_id = package_id('/PCWorkshop/' + container_name)
    chunks = [(struct.pack('<QHBB', meta['id'], 0, 0, 2), new_raw),
              (struct.pack('<QHBB', container_id, 0, 0, 10), package_header(container_id, [meta]))]
    write_container(utoc, chunks, {FACE_DIR + target_name + '.uasset': 0}, container_id)
    shutil.copyfile(STUB, out / (container_name + '.pak'))
    return result


def main(argv=None):
    ap = argparse.ArgumentParser(description='复制一份 3D 脸模给自制卡号（打 ~mods IoStore 包）')
    ap.add_argument('--card', required=True, help='目标卡号（14 位）')
    ap.add_argument('--from', dest='source_card', help='复制哪张同人卡的脸（默认自动找同 person 的）')
    ap.add_argument('--group', choices=['ep00', 'ep01', 'lg00'], help='覆盖版本组（默认按设计推导）')
    ap.add_argument('--out', default=str(MODS), help='输出目录（默认 ~mods）')
    ap.add_argument('--name', help='容器名（默认 PCFace_<person>v<agent>_P）')
    ap.add_argument('--dry-run', action='store_true', help='只打印计划')
    ap.add_argument('--force', action='store_true', help='目标已存在也重做')
    args = ap.parse_args(argv)

    card_id = int(args.card)
    info = split_card(card_id)
    group = args.group or group_for(info['style'])
    if not group:
        raise SystemExit('设计段 0x%02X 没有对应版本组；用 --group 指定' % info['style'])
    person = info['person']
    target = face_name(person, group, info['agent'])

    source = None
    if args.source_card:
        src = split_card(int(args.source_card))
        if src['person'] != person:
            raise SystemExit('--from 的 person（%d）和目标卡（%d）不一致' % (src['person'], person))
        for path, idx, grp, agent in find_workshop(person, group):
            if grp == group:
                source = ('workshop', path)
                break
        if source is None:
            hit = find_base(person, group)
            if hit:
                source = ('base', hit[1], BASE_FACE_PAK, hit[0])
    else:
        found = find_workshop(person, group)
        if found:
            source = ('workshop', found[0][0])
        else:
            hit = find_base(person, group)
            if hit:
                source = ('base', hit[1], BASE_FACE_PAK, hit[0])
    if source is None:
        raise SystemExit('找不到 person %d 的脸资源（工坊包和 pc3600 都没有）' % person)

    res = build(card_id, source, target, out_dir=args.out, name=args.name,
                force=args.force, dry_run=args.dry_run)
    print('卡号        %d（%s / agent %d / person %d）' % (card_id, group, info['agent'], person))
    print('目标资源    %s' % res['target'])
    print('来源        %s' % res.get('source', '-'))
    print('容器        %s（%s B，imports %s）'
          % (res.get('container', '-'), res.get('bytes', '-'), res.get('imports', '-')))
    if res['status'] == 'exists':
        print('已存在，跳过（--force 可重做）')
    elif res['status'] == 'dry-run':
        print('DRY RUN —— 没有写文件；会写到 %s' % res['path'])
    else:
        print('已写入      %s' % res['path'])
    return 0


if __name__ == '__main__':
    sys.exit(main())
