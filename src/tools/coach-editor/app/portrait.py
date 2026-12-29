# -*- coding: utf-8 -*-
"""教练头像预览：从 ~mods 的明文容器里读 `Symbol/Coach/coach_<id>_.uasset`。

背景：教练没有 2D 头像文件，游戏用的是 180×180（工坊包这批是 128×128）的
贴图 uasset，路径 `/Game/Assets/ui/Data/Symbol/Coach/coach_<coach_id>_`。
原生包是 AES 加密的，这里只读**明文容器**（~mods 里那批），读到就出图，
读不到返回 None（界面显示占位）。

解码：PF_B8G8R8A8 → 取尾部 BGRA 像素；PF_DXT5 → 包一层 DDS 头交给 Pillow。
V3 的 Zen 贴图不能沿用旧直读：优先 `_data\\cue` 缓存，缺缓存时按需用 cue4parse 导出该教练。
"""
import io
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import coach_store  # noqa: E402  用它解析好的游戏根（环境变量 / root-path.txt / 往上找 / 弹窗）

ROOT = coach_store.ROOT
TOOL = os.path.dirname(HERE)
STUDIO = os.path.dirname(os.path.dirname(os.path.dirname(TOOL)))
VENDOR = os.path.join(HERE, 'vendor')
for _p in (VENDOR, os.path.join(STUDIO, 'src', 'shared', 'base', 'mod-pack')):
    if os.path.isdir(_p) and _p not in sys.path:
        sys.path.insert(0, _p)

CACHE = os.path.join(TOOL, '_data', 'portraits')
CUE = os.path.join(TOOL, '_data', 'cue')
# 明文容器可能在的地方
SEARCH_DIRS = (
    os.path.join(ROOT, 'game', 'PesConsole', 'Content', 'Paks'),
    os.path.join(ROOT, 'game', 'PesConsole', 'Content', 'Paks', '~mods'),
)

_index = None


def _decode(raw):
    from PIL import Image
    from modpack.uasset import package_names

    names = package_names(raw)
    fmt = next((n for n in names if n.startswith('PF_')), None)
    if fmt not in ('PF_B8G8R8A8', 'PF_DXT5'):
        return None
    head = struct.unpack_from('<16I', raw)
    at = raw.find(fmt.encode() + b'\0', head[13] + head[14])
    if at < 0:
        return None
    width, height, _ = struct.unpack_from('<iii', raw, at - 16)
    if not (0 < width <= 1024 and 0 < height <= 1024):
        return None

    if fmt == 'PF_B8G8R8A8':
        need = width * height * 4
        pixels = raw[len(raw) - 24 - need:len(raw) - 24]
        if len(pixels) != need:
            return None
        return Image.frombytes('RGBA', (width, height), pixels, 'raw', 'BGRA')

    # DXT5：拼一个 DDS 头
    need = width * height
    block = raw[len(raw) - 24 - need:len(raw) - 24]
    if len(block) != need:
        return None
    header = bytearray(128)
    header[0:4] = b'DDS '
    struct.pack_into('<I', header, 4, 124)
    struct.pack_into('<I', header, 8, 0x1 | 0x2 | 0x4 | 0x1000 | 0x80000)
    struct.pack_into('<I', header, 12, height)
    struct.pack_into('<I', header, 16, width)
    struct.pack_into('<I', header, 20, need)
    struct.pack_into('<I', header, 28, 1)          # mip count
    struct.pack_into('<I', header, 76, 32)         # pixelformat size
    struct.pack_into('<I', header, 80, 0x4)        # DDPF_FOURCC
    header[84:88] = b'DXT5'
    struct.pack_into('<I', header, 108, 0x1000)    # DDSCAPS_TEXTURE
    try:
        return Image.open(io.BytesIO(bytes(header) + bytes(block))).convert('RGBA')
    except Exception:
        return None


def _build_index():
    global _index
    _index = {}
    try:
        from modpack import Container
    except Exception:
        return
    for folder in SEARCH_DIRS:
        if not os.path.isdir(folder):
            continue
        for name in os.listdir(folder):
            if not name.endswith('.utoc'):
                continue
            utoc = os.path.join(folder, name)
            try:
                container = Container(utoc)
            except Exception:
                continue          # 加密/非本格式
            for path, chunk in container.paths.items():
                if 'Symbol/Coach/coach_' in path:
                    _index.setdefault(path, (utoc, chunk))


def index():
    if _index is None:
        _build_index()
    return _index


def path_for(coach_id):
    """返回 (utoc, chunk, path) 或 None。"""
    needle = 'coach_%s_.uasset' % coach_id
    for path, (utoc, chunk) in index().items():
        if path.endswith(needle) or ('Variation/' + needle) in path:
            return utoc, chunk, path
    return None


def png_for(coach_id):
    """取该教练的头像 PNG 路径；没有则 None。

    优先用 `导出头像.py` 从游戏里导出的图（`_data\\cue\\coach_<id>_.png`，加密原生包也覆盖），
    没有再退回明文容器现场解码。
    """
    p = os.path.join(CUE, 'coach_%s_.png' % coach_id)
    if os.path.isfile(p):
        return p

    # V3 的 Zen 贴图不能用旧的 package_names 直读；缺缓存时用 cue4parse 导这一张。
    try:
        exported = _export_v3_png(coach_id)
        if exported:
            return exported
    except Exception:
        pass

    hit = path_for(coach_id)
    if not hit:
        return None
    utoc, chunk, path = hit
    os.makedirs(CACHE, exist_ok=True)
    out = os.path.join(CACHE, '%s.png' % coach_id)
    if os.path.isfile(out) and os.path.getmtime(out) >= os.path.getmtime(utoc):
        return out
    try:
        from modpack import Container
        raw = Container(utoc).read_chunk(chunk)
        image = _decode(raw)
        if image is None:
            return None
        image.save(out)
        return out
    except Exception:
        return None


def _export_v3_png(coach_id):
    """V3: 单个教练头像按需导出到 _data\\cue（cue_env 自动选 UE5_7 + usmap）。"""
    cr = os.path.join(STUDIO, 'src', 'shared', 'base', 'card-render', 'cardrender')
    if os.path.isdir(cr) and cr not in sys.path:
        sys.path.insert(0, cr)
    import cue_env
    if not cue_env.is_v3():
        return None
    key = cue_env.aes_key()
    if not key:
        return None
    exe = os.path.join(str(cue_env.cue_dir()), 'cue4parse.exe')
    if not os.path.isfile(exe):
        return None
    import shutil
    import subprocess
    import tempfile
    os.makedirs(CUE, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix='coach-%s-' % coach_id, dir=CUE)
    try:
        cmd = [exe, '-i', os.path.join(ROOT, 'game'), '-k', key,
               *cue_env.args('coach'), '-p', '*Symbol/Coach/coach_%s_*' % coach_id,
               '-f', 'png', '-o', tmp, '-y']
        proc = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8',
                              errors='ignore', timeout=60,
                              creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        if proc.returncode != 0:
            return None
        want = 'coach_%s_.png' % coach_id
        found = None
        for dirpath, _dirs, files in os.walk(tmp):
            if want in files:
                found = os.path.join(dirpath, want)
                break
        if not found:
            return None
        dst = os.path.join(CUE, want)
        shutil.copyfile(found, dst)
        return dst
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def summary():
    cue = 0
    if os.path.isdir(CUE):
        cue = len([n for n in os.listdir(CUE) if n.endswith('.png')])
    idx = index()
    return {'cue': cue, 'containers': len({v[0] for v in idx.values()}), 'coaches': len(idx)}
