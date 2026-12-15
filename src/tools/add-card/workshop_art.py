# -*- coding: utf-8 -*-
"""自制卡立绘：从工坊容器（PCWorkshop_Portraits_P）里按卡号读出来。

为什么需要它：自制卡（`published-record`）没有官方 `Variation2022` 资源，cue4parse 导不出原画；
但它们自己的立绘就在工坊容器里，加卡器预览可以读这个。

- 只读、按块 seek，不把 650MB 容器读进内存
- 纹理是 **BGRA**（实测 `R=byte2 G=byte1 B=byte0 A=byte3`），alpha 是真的透明，不是换卡面工具写入的 B,G,R,0xFF
- 索引与容器快照都在 `work/ef27-card-tool`（`data/` + `original/`）；`~mods` 里的活动容器被改过后
  大小/偏移都变，用同一份索引会读错，所以默认读 `original/` 快照

`root` 参数可显式指定养成版根目录（发行包里 ROOT 是运行时定位的，见 addcard.apply_root）。
"""
import json
import os
import struct
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAME = "PCWorkshop_Portraits_P"
_index_cache = {}


def _paths(root=None):
    studio = HERE.parents[2]             # 开发树：EF27-Studio
    if root:
        base = Path(root)
    else:
        env = os.environ.get('EF27_GAME_ROOT') or os.environ.get('EF27_ADD_CARD_ROOT')
        try:
            hint = (studio / 'root-path.txt').read_text(encoding='utf-8').strip().strip('"')
        except OSError:
            hint = ''
        base = Path(env) if env else (Path(hint) if hint else None)
    if base is None:
        raise RuntimeError('找不到游戏根目录：设置 EF27_GAME_ROOT 或在 Studio 根目录写 root-path.txt')
    tool = studio / 'src' / 'tools' / 'card-redraw' / '_data' / 'pc1000'
    return base, tool


def _load_index(tool):
    key = str(tool)
    if key in _index_cache:
        return _index_cache[key] or None
    data = tool / "index"
    try:
        manifest = json.load(open(data / "manifest.json", encoding="utf-8"))["chunk_paths"]
        blocks_of = json.load(open(data / "chunk_blocks.json", encoding="utf-8"))
        rows = json.load(open(data / "streams.json", encoding="utf-8"))
        blocks = [(r["offset"], r["clen"], r["ulen"]) for r in rows]
    except (OSError, ValueError, KeyError):
        _index_cache[key] = {}
        return None
    by_base = {}
    for cid, path in manifest.items():
        by_base.setdefault(path.rsplit("/", 1)[-1], cid)
    _index_cache[key] = {"by_base": by_base, "blocks_of": blocks_of, "blocks": blocks}
    return _index_cache[key]


def container_path(root=None):
    base, tool = _paths(root)
    for p in (tool / "original" / (NAME + ".ucas"),
              base / "game" / "PesConsole" / "Content" / "Paks" / "~mods" / (NAME + ".ucas")):
        if p.is_file():
            return p
    return None


def available(root=None):
    _base, tool = _paths(root)
    return bool(_load_index(tool)) and container_path(root) is not None


def _payload(fh, cid, idx):
    a, b = idx["blocks_of"][cid]
    parts = []
    for i in range(a, b):
        off, clen, _ulen = idx["blocks"][i]
        fh.seek(off)
        parts.append(zlib.decompress(fh.read(clen)))
    return b"".join(parts)


def _decode(payload):
    if len(payload) < 40:
        return None
    w, h = struct.unpack_from("<II", payload, len(payload) - 24)
    if not (0 < w <= 4096 and 0 < h <= 4096):
        return None
    need = w * h * 4
    start = len(payload) - 24 - need
    if start < 0:
        return None
    px = payload[start:start + need]
    if len(px) != need:
        return None
    buf = bytearray(need)
    buf[0::4] = px[2::4]      # R <- B 通道
    buf[1::4] = px[1::4]      # G
    buf[2::4] = px[0::4]      # B <- R 通道
    buf[3::4] = px[3::4]      # A
    from PIL import Image
    return Image.frombytes("RGBA", (w, h), bytes(buf))


def _names(card_id):
    """候选文件名，按 大图 > 方图 > 小图 的顺序（Variation2022 与根目录同名，取先命中的）。"""
    return ["%s_l.uasset" % card_id, "%sf.uasset" % card_id, "%s_.uasset" % card_id]


def load_card_art(card_id, root=None):
    """卡号 -> PIL 图（RGBA），读不到返回 None。"""
    _base, tool = _paths(root)
    idx = _load_index(tool)
    path = container_path(root)
    if not idx or path is None:
        return None
    by_base = idx["by_base"]
    for name in _names(str(card_id)):
        chunk = by_base.get(name)
        if not chunk:
            continue
        try:
            with open(path, "rb") as fh:
                return _decode(_payload(fh, chunk, idx))
        except (OSError, KeyError, zlib.error, struct.error):
            return None
    return None
