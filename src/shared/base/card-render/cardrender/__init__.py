# -*- coding: utf-8 -*-
r"""卡面渲染共享库（唯一实现）。

`work/ef27-base/card-render/cardrender/` 里是全部渲染代码：
preview / render / face / compose_card / layers / anim_preview / usm / cardface，
素材在 `cardrender\frames` + `native-layers.json`。

加卡器、换卡面工具都从这里 import（`from cardrender import preview` 等）。2026-12-11 起
`work\ef27-card-redraw\` 根层与 `tools\` 的别名垫片全部删除，卡面重绘只留一套 `redraw_ui`。

缓存指向（可用环境变量覆盖）：`EF27_CARD_ORIG`（orig-cache）、`EF27_CARD_EMBLEMS`、
`EF27_CARD_ANIM`、`EF27_CARD_INDEX`、`EF27_CARD_ART_CACHE`。
"""
import importlib
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
from cardrender_paths import studio_root

STUDIO = studio_root(HERE)         # 开发树返回 checkout；发行包返回 EF27_GAME_ROOT
if not os.environ.get('EF27_GAME_ROOT'):
    try:
        _hint = (STUDIO / 'root-path.txt').read_text(encoding='utf-8').strip().strip('"')
    except OSError:
        _hint = ''
    if not _hint:
        raise RuntimeError('找不到游戏根目录：设置 EF27_GAME_ROOT，或在 %s\\root-path.txt 写入游戏根' % STUDIO)
    os.environ['EF27_GAME_ROOT'] = _hint
ROOT = Path(os.environ['EF27_GAME_ROOT'])


def _load(name):
    """按包内文件重新导入一个子模块。

    旧路径的垫片（`work\\ef27-card-redraw\\preview.py`）会先 `import cardrender` 再把自己替换成真模块，
    这时 `sys.modules[name]` 里还是那个半初始化的垫片；先 pop 掉再 import，才能拿到包内真模块。
    """
    sys.modules.pop(name, None)
    return importlib.import_module(name)


runtime_map = _load('runtime_map')
layers = _load('layers')
face = _load('face')
cardface = _load('cardface')          # compose_card / render 都 `import cardface`
compose_card = _load('compose_card')
preview = _load('preview')            # 依赖 layers / compose_card
render = _load('render')
usm = _load('usm')
anim_preview = _load('anim_preview')

CANVAS = (240, 340)


def static_card(card_id, row=None, size=CANVAS, date=True):
    """合成一张完整静态卡面（真实底纹 → 人物 → 卡框/文字/星级/队徽）。"""
    orig = preview.fetch_orig(int(card_id))
    return preview.compose_layers(orig, {}, card_id=int(card_id), full=True,
                                  row=row, size=size, date=date)


def anim_frames(card_id, row=None, size=CANVAS):
    """动态背景帧 (frames, layer, mode)；没有动效层抛 RuntimeError。"""
    orig = preview.fetch_orig(int(card_id))
    layer = anim_preview.background_layer(int(card_id))
    mode = '背景'
    if not layer:
        layer = anim_preview.overlay_layer(int(card_id))
        mode = '流光'
    elif '_f10_' in layer:
        mode = '流光'
    if not layer:
        raise RuntimeError('这张卡没有动态背景层')
    frames, _cached = anim_preview.frames(layer)
    base = preview.compose_layers(orig, {}, card_id=int(card_id), size=size,
                                  text=False, full=False)
    mask = preview.person_mask(int(card_id))
    out = []
    for frame in frames:
        if mode == '背景':
            canvas = anim_preview.composite_behind(base, frame, mask)
        else:
            canvas = anim_preview.composite(base, frame, anim_preview.OVERLAY_BLEND)
        out.append(canvas)
    return out, layer, mode


def fetch_orig(card_id):
    return preview.fetch_orig(int(card_id))


def skip_static_for(card_type, fallback=None):
    return preview.skip_static_for(card_type, fallback)


def design_fallback_allowed(card_id):
    return preview._allow_design_fallback(card_id)


def is_dark(path):
    return preview._is_dark(path)


def client_ready():
    return bool(preview and render and face and cardface)
