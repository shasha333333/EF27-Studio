# -*- coding: utf-8 -*-
"""判断某张卡的卡面资源是不是落在 `ProgramData\\...\\Download\\pc9xxx` 更新包里。

**为什么要判**：`~mods` 的容器压不过更新包——同名资源游戏优先读更新包。
2026-11-30 实测（天然对照，三张卡都是 0601 / ShowTime）：

| 卡号 | 结果 | 资源所在 |
|---|---|---|
| 106772887089344 | 替换生效 | 基础包 / 工坊包 |
| 106793288192357 | 不生效 | `pc9258_console_win` |
| 106801609617192 | 不生效 | `pc9270_console_win` |

更新包在 `release-startup.txt` 校验清单里，不能改，所以这类卡出包一律不会在游戏里生效；
GUI 只给标记并禁用替换/出包选项（见 `redraw_panels._design_label` 旁边的 `_update_hit`）。

实现：只读 `.utoc` **明文头**里的 chunk id 表（不 AES、不读 .ucas），启动扫一次（约 20 个文件、几百 KB）。
"""
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent      # app/core
PROJ = HERE.parent.parent                   # player-workshop
_APP = HERE.parent
if str(_APP) not in sys.path:
    sys.path.insert(0, str(_APP))
import roots  # noqa: E402
ROOT = Path(roots.GAME_ROOT)                # 游戏根
STUDIO = Path(roots.STUDIO)
CARD_RENDER = STUDIO / 'src' / 'shared' / 'base' / 'card-render'   # 渲染库真实现（cardrender 包）
# 发行包里 cardrender 就摊在本目录（`HERE\cardrender`），这时不再指开发目录，免得加载到旧副本
if not (HERE / 'cardrender').is_dir() and CARD_RENDER.is_dir() and str(CARD_RENDER) not in sys.path:
    sys.path.insert(0, str(CARD_RENDER))

from cardrender import layers   # 槽位清单（cardrender.layers）

DOWNLOAD = ROOT / 'game' / 'ProgramData' / 'KONAMI' / 'eFootball' / 'ST' / 'Download'
CONTENT = 'PesConsole/Content/'
MAGIC = b'-==--==--==--==-'

_containers = None          # [(stem, {12B chunk id, ...}), ...]
_memo = {}                  # 卡号 -> 命中的更新包（None = 基础包）

# 参与「能不能换」判定的槽位（卡面重绘真正会写的层；其余层不影响卡面替换结论）
KEY_SLOTS = ('_', '_l', 'f01', 'f09', 'm01')


def _package_id(name):
    """和打包器同一个哈希：CityHash64(小写包名 UTF-16LE)。"""
    import sys
    p = str(STUDIO / 'src' / 'shared' / 'base' / 'mod-pack')
    if p not in sys.path:
        sys.path.insert(0, p)
    from modpack.uasset import package_id
    return package_id(name)


def _chunk_id(name):
    return struct.pack('<QHBB', _package_id(name), 0, 0, 2)


def _read_ids(utoc):
    """读一个 IoStore 容器的 chunk id 表（在明文头里）。失败返回空集。"""
    try:
        with utoc.open('rb') as f:
            head = f.read(144)
            if len(head) < 144 or head[:16] != MAGIC:
                return set()
            hsz, count = struct.unpack_from('<I', head, 20)[0], struct.unpack_from('<I', head, 24)[0]
            if not (0 < count < 1 << 20) or hsz != 144:
                return set()
            f.seek(hsz)
            body = f.read(count * 12)
    except OSError:
        return set()
    return {body[i * 12:(i + 1) * 12] for i in range(count)}


def containers():
    """[(容器名, chunk id 集合)]，进程内只扫一次。"""
    global _containers
    if _containers is None:
        out = []
        if DOWNLOAD.is_dir():
            for utoc in sorted(DOWNLOAD.glob('*.utoc')):
                out.append((utoc.stem.replace('_console_win', ''), _read_ids(utoc)))
        _containers = out
    return _containers


def _card_ids(card_id):
    """这张卡会被替换的那些槽位对应的 chunk id（路径取自 native-layers 的 slot.path）。"""
    from cardrender import layers
    try:
        slots = layers.slots(card_id)
    except Exception:                     # noqa: BLE001  索引缺卡
        return set()
    ids = set()
    for slot in slots:
        if slot['name'] not in ('_', '_l', 'f01', 'f09', 'm01') or not slot.get('present'):
            continue
        path = str(slot['path']).replace('\\', '/')
        if not path.startswith(CONTENT):
            continue
        rel = path[len(CONTENT):]
        if rel.endswith('.uasset'):
            rel = rel[:-7]
        ids.add(_chunk_id('/Game/' + rel))
    return ids


def report(card_id):
    """这张卡**每个可替换槽位**是不是落在更新包里。

    返回 `{'pak': 包名或 None, 'blocked': [槽位名…], 'total': 参与判定的槽位数}`。
    `blocked` 为空 = 全部能换；`len(blocked) == total` = 全被更新包挡住（= 不可替换）。
    """
    out = {'pak': None, 'blocked': [], 'total': 0}
    try:
        slots = layers.slots(card_id)
    except Exception:                     # noqa: BLE001  索引缺卡
        return out
    for slot in slots:
        name = slot.get('name')
        if name not in KEY_SLOTS or not slot.get('present'):
            continue
        out['total'] += 1
        path = str(slot.get('path') or '').replace('\\', '/')
        if not path.startswith(CONTENT):
            continue
        rel = path[len(CONTENT):]
        if rel.endswith('.uasset'):
            rel = rel[:-7]
        cid = _chunk_id('/Game/' + rel)
        for pack_name, known in containers():
            if cid in known:
                out['blocked'].append(name)
                if out['pak'] is None:
                    out['pak'] = pack_name
                break
    return out


def hit_of(card_id):
    """这张卡的原生卡面在哪个更新包里；没有命中返回 None。

    返回容器简称，如 `pc9270`。命中即意味着：`~mods` 出包不会在游戏里生效。
    """
    key = str(card_id)
    if key in _memo:
        return _memo[key]
    found = report(card_id)['pak']
    _memo[key] = found
    return found


if __name__ == '__main__':                # 自查：三个已知答案
    import sys
    sys.path.insert(0, str(HERE))
    for cid in ('106772887089344', '106793288192357', '106801609617192'):
        print(cid, '->', hit_of(cid) or '基础包（可覆盖）')
