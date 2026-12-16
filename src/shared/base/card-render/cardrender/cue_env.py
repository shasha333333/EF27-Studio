# -*- coding: utf-8 -*-
"""cue4parse 调用参数：按游戏环境选 UE 版本与 usmap。

V2.1（游戏 6.1 / UE4.27）→ GAME_UE4_27，无 usmap。
V3（游戏 6.2 / UE5.7）→ GAME_UE5_7 + studio\\tools\\asset-decoder\\*.usmap，
否则 cue4parse 只能列资源、导出资产会报 "Could not load standard asset"。

工具路径配置：base/tool-paths.json（根目录相对路径，默认取发行清单中的文件）。
可用环境变量覆盖：EF27_CUE_GAME、EF27_CUE_MAPPINGS、EF27_FFMPEG、EF27_CUE_TOOL、EF27_CUE4PARSE。
"""
import json
import os
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
from cardrender_paths import studio_root
STUDIO = studio_root(HERE)
TOOL_CONFIG = 'src/shared/base/tool-paths.json'


def game_root():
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


def _configured_tool(name, manifest_path):
    """Resolve a root-relative tool path from work/ef27-base/tool-paths.json."""
    root = game_root()
    configured = manifest_path
    try:
        data = json.loads((STUDIO / TOOL_CONFIG).read_text(encoding='utf-8-sig'))
        configured = data.get(name) or manifest_path
    except (OSError, ValueError):
        pass
    path = Path(configured)
    return path if path.is_absolute() else root / path


def _growth_meta(root):
    try:
        return json.loads((root / 'growth-update.json').read_text(encoding='utf-8-sig'))
    except (OSError, ValueError):
        return {}


def is_v3(root=None):
    root = Path(root) if root else game_root()
    meta = _growth_meta(root)
    if str(meta.get('version') or '') == 'V3':
        return True
    steam = meta.get('steam') or []
    if steam and isinstance(steam[0], dict) and str(steam[0].get('version') or '').startswith('6.2'):
        return True
    return (root / 'studio' / 'tools' / 'asset-decoder' / 'eFootball-6.2.usmap').is_file()


def game(kind='card'):
    env = (os.environ.get('EF27_CUE_GAME') or '').strip()
    if env:
        return env
    if is_v3():
        return 'GAME_UE5_7'
    return 'GAME_UE4_26' if kind == 'coach' else 'GAME_UE4_27'


def mappings():
    env = (os.environ.get('EF27_CUE_MAPPINGS') or '').strip()
    if env and Path(env).is_file():
        return env
    base = game_root() / 'studio' / 'tools' / 'asset-decoder'
    if base.is_dir():
        files = sorted(base.glob('*.usmap'))
        for p in files:
            if '6.2' in p.name or '6_2' in p.name:
                return str(p)
        if files:
            return str(files[0])
    return None


def args(kind='card'):
    """返回可直接展开进 cue4parse 命令的 [-g ..., -m ...]。"""
    out = ['-g', game(kind)]
    mapping = mappings()
    if mapping:
        out += ['-m', mapping]
    return out


def ffmpeg():
    env = (os.environ.get('EF27_FFMPEG') or '').strip()
    if env:
        return env
    p = _configured_tool('ffmpeg', 'studio/tools/video/ffmpeg.exe')
    if p.is_file():
        return str(p)
    # Disabled legacy workspace copy during this path trial:
    # root / 'work' / 'ef27-base' / 'bin' / 'ffmpeg' / 'ffmpeg.exe'
    return 'ffmpeg'


def aes_key():
    r"""AES key：环境变量 → 本工作区主 skill 手册；只读，不打印、不落盘。

    只读取当前工作区的 `.dsh\skills`（V3），不访问 V2 旧环境；
    也可用 EF27_CARD_KEY / EF27_ADD_CARD_KEY / EF27_AES_KEY 环境变量。
    """
    for name in ('EF27_CARD_KEY', 'EF27_ADD_CARD_KEY', 'EF27_AES_KEY'):
        key = (os.environ.get(name) or '').strip().strip('"').strip("'")
        if key.lower().startswith('0x'):
            key = key[2:]
        if re.fullmatch(r'[0-9a-fA-F]{64}', key):
            return key
    cands = [STUDIO / '.dsh' / 'skills' / 'ef27-growth-modding' / 'SKILL.md']
    seen = set()
    for path in cands:
        try:
            path = path.resolve()
        except OSError:
            continue
        if path in seen or not path.is_file():
            continue
        seen.add(path)
        try:
            text = path.read_text('utf-8', 'replace')
        except OSError:
            continue
        m = re.search(r'0x([0-9a-fA-F]{64})', text)
        if m:
            return m.group(1)
    return None


def cue_exe():
    explicit = (os.environ.get('EF27_CUE4PARSE') or '').strip()
    if explicit:
        return Path(explicit)
    env = (os.environ.get('EF27_CUE_TOOL') or '').strip()
    if env:
        path = Path(env)
        return path if path.suffix.lower() == '.exe' else path / 'cue4parse.exe'
    # Disabled legacy workspace copy during this path trial:
    # root / 'work' / 'ef27-base' / 'bin' / 'cue4parse' / 'cue4parse.exe'
    return _configured_tool('cue4parse', 'studio/tools/asset-decoder/cue4parse.exe')


def cue_dir():
    explicit = (os.environ.get('EF27_CUE4PARSE') or '').strip()
    if explicit:
        return Path(explicit).parent
    env = (os.environ.get('EF27_CUE_TOOL') or '').strip()
    if env:
        path = Path(env)
        return path.parent if path.suffix.lower() == '.exe' else path
    return cue_exe().parent
