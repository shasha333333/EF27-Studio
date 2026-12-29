"""ef27 ~mods 打包库：V2 模板克隆 Texture2D → IoStore v2；V3 走 legacy 模板 + retoc to-zen(UE5_7)。

来源：作者工具 `Trians\\eFootball-PC大小头像生成工具\\portrait_kit`（iostore/uasset/cityhash 为原样拷贝），
本文件把“只认头像路径 + 固定 5 张图”的部分换成通用条目模型：任意资源路径 × 任意模板 × 任意尺寸。

典型用法：
    from modpack import build
    files = build.write_mod('out', 'MyMod_P', {
        '/Game/Assets/ui/Data/Thumbnail/Skill/Tex2160/Skill_OneTouchPass': build.image_item('icon.png', 'skill2160'),
    })

V3 说明：`write_mod()` 会自动识别 V3，图片条目先由 `legacy_edit` 生成 UE5.7 legacy 包，
再调用 `retoc to-zen` 生成 v8 IoStore / SoftPackageReferencesOffset 容器；旧 V2 路径保留。
"""
from __future__ import annotations

import json
import os
import re
import shutil
import struct
import subprocess
import tempfile
from pathlib import Path

from .iostore import INV, write_container
from .uasset import package_header, package_id, package_names, texture

HERE = Path(__file__).resolve().parent.parent
TEMPLATES = HERE / 'templates'
TEMPLATES_V3 = HERE / 'templates_v3'
STUDIO = HERE.parents[3]                          # 开发树：EF27-Studio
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
CONTENT = 'PesConsole/Content/'
NAME_RE = re.compile(r'[A-Za-z0-9_]{1,60}_P')


def _game_is_v3(root=None):
    root = Path(root or ROOT)
    try:
        meta = json.loads((root / 'growth-update.json').read_text(encoding='utf-8-sig'))
        if str(meta.get('version') or '') == 'V3':
            return True
        steam = meta.get('steam') or []
        if steam and isinstance(steam[0], dict) and str(steam[0].get('version') or '').startswith('6.2'):
            return True
    except (OSError, ValueError):
        pass
    return (root / 'studio' / 'tools' / 'asset-decoder' / 'eFootball-6.2.usmap').is_file()


def _retoc_exe():
    env = os.environ.get('EF27_RETOC')
    if env and Path(env).is_file():
        return Path(env)
    for p in (HERE.parent / 'bin' / 'retoc' / 'retoc.exe',
              STUDIO / 'src' / 'shared' / 'base' / 'bin' / 'retoc' / 'retoc.exe'):
        if p.is_file():
            return p
    raise RuntimeError('V3 写层需要 retoc.exe（可设 EF27_RETOC）')


def _zen_engine():
    return (os.environ.get('EF27_ZEN_ENGINE') or 'UE5_7').strip()


# ---------------------------------------------------------------- 模板

def platform_info(raw):
    """解析模板包的关键字段：像素格式、原始尺寸、mip 数、export 数。"""
    header = struct.unpack_from('<16I', raw)
    names = package_names(raw)
    formats = [n for n in names if n.startswith('PF_')]
    if len(formats) != 1:
        raise ValueError('模板里没有唯一的像素格式：%r' % formats)
    marker = formats[0].encode() + b'\0'
    at = raw.find(marker, header[13] + header[14])
    if at < 0 or raw.find(marker, at + 1) >= 0:
        raise ValueError('找不到唯一的原生贴图平台数据')
    width, height, _packed = struct.unpack_from('<iii', raw, at - 16)
    first_mip, mips = struct.unpack_from('<ii', raw, at + len(marker))
    return {
        'format': formats[0],
        'width': width,
        'height': height,
        'mips': mips,
        'exports': (header[12] - header[11]) // 72,
        'foreign_names': [n for n in names if n.startswith('/Game/') and n != names[0]],
    }


def scan_templates(folder=None):
    """把 templates/ 里每个 .uasset 的元数据写进 templates.json；返回表。"""
    folder = Path(folder or TEMPLATES)
    table = {}
    for path in sorted(folder.glob('*.uasset')):
        raw = path.read_bytes()
        info = platform_info(raw)
        table[path.stem] = {'info': info, 'bytes': len(raw)}
    (folder / 'templates.json').write_text(
        json.dumps(table, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    return table


def load_templates(folder=None, names=None):
    """读取模板表；names 给定时只返回这些模板，缺哪个就报错。"""
    folder = Path(folder or TEMPLATES)
    meta_path = folder / 'templates.json'
    if not meta_path.is_file():
        scan_templates(folder)
    meta = json.loads(meta_path.read_text('utf-8-sig'))
    wanted = list(meta) if names is None else list(names)
    out = {}
    for key in wanted:
        if key not in meta:
            raise ValueError('没有模板 %r（现有的：%s）' % (key, ', '.join(sorted(meta))))
        out[key] = {'raw': (folder / (key + '.uasset')).read_bytes(), **meta[key]}
    return out


# ---------------------------------------------------------------- 条目

def paths_for(path):
    """'/Game/A/B'、'PesConsole/Content/A/B'、'A/B' → (容器内路径, 包名)。"""
    text = str(path).replace('\\', '/').strip().lstrip('/')
    if text.endswith('.uasset'):
        text = text[:-7]
    if text.startswith(CONTENT):
        rel = text[len(CONTENT):]
    elif text.startswith('Game/'):
        rel = text[len('Game/'):]
    else:
        rel = text
    parts = rel.split('/')
    if not rel or '..' in parts or ':' in rel or any(not p for p in parts):
        raise ValueError('资源路径不合法：%r' % path)
    return CONTENT + rel + '.uasset', '/Game/' + rel


def image_item(image, template, size=None, fit='cover'):
    """图片条目。image 为路径或 PIL.Image。

    size=None 时图片尺寸原样成为贴图尺寸；给了 (w, h) 才缩放：
    fit=cover 铺满裁切、contain 完整放入（透明补边）、stretch 直接拉伸。
    """
    return {'kind': 'image', 'image': image, 'template': template, 'size': size, 'fit': fit}


def package_item(raw_package, template):
    """现成包条目（自己改好的 .uasset 字节）；记录仍取模板的 export/bundle 数。"""
    return {'kind': 'package', 'raw': raw_package, 'template': template}


def _load_image(image):
    from PIL import Image
    if isinstance(image, Image.Image):
        return image.convert('RGBA')
    with Image.open(image) as opened:
        return opened.convert('RGBA')


def _resize(picture, size, fit):
    from PIL import Image, ImageOps
    if fit == 'cover':
        return ImageOps.fit(picture, size, Image.LANCZOS)
    if fit == 'contain':
        return ImageOps.pad(picture, size, Image.LANCZOS, color=(0, 0, 0, 0))
    if fit == 'stretch':
        return picture.resize(size, Image.LANCZOS)
    raise ValueError('fit 只能是 cover / contain / stretch')


def encode_item(path, item, tmpl):
    """一个条目 → (容器内资源路径, 包字节, 包存储记录)。"""
    resource, package_name = paths_for(path)
    template = tmpl[item['template']]
    raw = template['raw']
    info = template['info']
    if info['exports'] != 1:
        raise ValueError('%s：只支持单 export 的贴图包（模板有 %d 个）' % (item['template'], info['exports']))
    if info['mips'] not in (0, 1):
        raise ValueError('%s：模板有 %d 层 mip，当前只支持单层（或已清零的模板）' % (item['template'], info['mips']))
    if info['foreign_names']:
        raise ValueError('%s：模板引用了别的资源 %r，暂不支持' % (item['template'], info['foreign_names'][:3]))

    if item['kind'] == 'package':
        package = item['raw']
        if package_names(package)[0] != package_name:
            raise ValueError('%s：现成包的包名与目标路径不一致' % resource)
        record = {'id': package_id(package_name), 'exports': info['exports'], 'bundles': 1, 'imports': []}
    else:
        picture = _load_image(item['image'])
        if item.get('size'):
            picture = _resize(picture, tuple(item['size']), item.get('fit') or 'cover')
        package, record = texture(raw, package_name, picture)
        record.update(exports=info['exports'], bundles=1, imports=[])
    return resource, package, record
    return resource, package, record


# ---------------------------------------------------------------- 打包

def _write_mod_v3(folder, name, items):
    """V3：legacy BGRA 模板 → 按路径改名/改尺寸/换像素 → retoc to-zen(UE5_7)。

    旧图片模板（templates/*.uasset）是 V2 旧 Zen 结构，不能直接进 V3；
    templates_v3 是从 V3 官方关卡提取、经 retoc to-legacy 得到的 legacy 包。
    retoc 同时生成 V3 的 v8 IoStore（SoftPackageReferencesOffset 容器头）。
    """
    from . import legacy_edit
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    tu = TEMPLATES_V3 / 'bgra_240x340.uasset'
    te = TEMPLATES_V3 / 'bgra_240x340.uexp'
    if not tu.is_file() or not te.is_file():
        raise RuntimeError('缺少 V3 legacy 模板：%s / %s' % (tu, te))
    tmp = Path(tempfile.mkdtemp(prefix='.v3in-', dir=str(folder)))
    tmp_out = Path(tempfile.mkdtemp(prefix='.v3out-', dir=str(folder)))
    try:
        for path, item in sorted(items.items()):
            if item.get('kind') != 'image':
                raise ValueError('V3 写层暂只支持图片条目，不支持 %r' % item.get('kind'))
            resource, package_name = paths_for(path)
            picture = _load_image(item['image'])
            if item.get('size'):
                picture = _resize(picture, tuple(item['size']), item.get('fit') or 'cover')
            w, h = picture.size
            ub, ue, _meta = legacy_edit.make_legacy_texture(tu, te, package_name, picture, w, h)
            dest = tmp / resource
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(ub)
            dest.with_suffix('.uexp').write_bytes(ue)
        output = tmp_out / (name + '.utoc')
        proc = subprocess.run(
            [str(_retoc_exe()), 'to-zen', '--version', _zen_engine(), str(tmp), str(output)],
            capture_output=True, text=True, encoding='utf-8', errors='replace',
            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        if proc.returncode != 0:
            raise RuntimeError('retoc to-zen 失败：%s' % ((proc.stderr or proc.stdout)[-500:]))
        files = [output.with_suffix(s) for s in ('.pak', '.utoc', '.ucas')]
        if not all(p.is_file() for p in files):
            raise RuntimeError('retoc 输出不完整：%s' % [str(p) for p in files if not p.is_file()])
        moved = []
        for src in files:
            dst = folder / src.name
            os.replace(str(src), str(dst))
            moved.append(dst)
        # retoc 自带的空 pak 与 V3 作者工具/实机容器的 stub 不同；优先换成 V3 ~mods 里已知可挂载的 stub。
        stub = TEMPLATES_V3 / 'stub.pak'
        if stub.is_file():
            shutil.copyfile(str(stub), str(folder / (name + '.pak')))
        return moved
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        shutil.rmtree(tmp_out, ignore_errors=True)


def write_mod(folder, name, items, templates=None):
    """写 <folder>/<name>.pak/.utoc/.ucas。items: {资源路径: 条目}。已存在则报错，不覆盖。"""
    if not NAME_RE.fullmatch(name or ''):
        raise ValueError('容器名只能用字母/数字/下划线，并以 _P 结尾，例如 MyMod_P')
    if _game_is_v3():
        return _write_mod_v3(folder, name, items)
    folder = Path(folder)
    tmpl = load_templates(names={it['template'] for it in items.values()}) if templates is None else templates
    chunks, paths, records = [], {}, []
    container_id = package_id('/PCWorkshop/' + name)
    for path, item in sorted(items.items()):
        resource, package, record = encode_item(path, item, tmpl)
        if resource in paths:
            raise ValueError('资源路径重复：' + resource)
        if len(package) > (1 << 32):
            raise ValueError('单个资源超过 4 GiB：' + resource)
        paths[resource] = len(chunks)
        chunks.append((struct.pack('<QHBB', record['id'], 0, 0, 2), package))
        records.append(record)
    if len(chunks) > INV // 16:
        raise ValueError('资源太多')
    chunks.append((struct.pack('<QHBB', container_id, 0, 0, 10), package_header(container_id, records)))
    output = folder / (name + '.utoc')
    write_container(output, chunks, paths, container_id)
    shutil.copyfile(TEMPLATES / 'stub.pak', output.with_suffix('.pak'))
    return [output.with_suffix(s) for s in ('.pak', '.utoc', '.ucas')]
