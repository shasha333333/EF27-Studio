# -*- coding: utf-8 -*-
"""卡面重绘 · 公共常量与基础设施（2026-11-29 从 redraw_ui.py 拆出）。

**只放「不依赖 App」的东西**：路径、颜色、卡种短名、默认选项、`_Runner`、占位图字体。
卡表数据见 `redraw_cards.py`；界面见 `redraw_{panels,slots,drag,preview,build}.py`；
入口 `redraw_ui.py` 只做 `App` 组合 + `main()`。
"""
import json
import os
import queue
import sys
import threading
from pathlib import Path

HERE = Path(__file__).resolve().parent      # app/core
PROJ = HERE.parent.parent                   # player-workshop
APP = PROJ / 'app'                          # 代码 + 持久数据
CACHE = PROJ / 'cache'                      # 临时/缓存（日志、卡表缓存、导出、备份）
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(APP))
import roots  # noqa: E402
ROOT = Path(roots.GAME_ROOT)                # 游戏根（含 data\gateway\my-team.sqlite3）
STUDIO = Path(roots.STUDIO)                 # 开发树：EF27-Studio
sys.path.insert(0, str(STUDIO / 'src' / 'shared' / 'base' / 'mod-pack'))
CARD_RENDER = STUDIO / 'src' / 'shared' / 'base' / 'card-render'   # 渲染库真实现（cardrender 包）
# 发行包里 cardrender 就摊在本目录（`HERE\cardrender`），这时不再指开发目录，免得加载到旧副本
if not (HERE / 'cardrender').is_dir() and CARD_RENDER.is_dir() and str(CARD_RENDER) not in sys.path:
    sys.path.insert(0, str(CARD_RENDER))

SAVE = ROOT / 'data' / 'gateway' / 'my-team.sqlite3'

CARDS_CACHE = CACHE / 'cards.json'

# 2026-11-29 用户要求：工具根目录**只留代码/文档/启动器**，所有资源、缓存、产物、日志
# 一律进 `_data\`（别再往根目录丢 PNG、export-*、缓存目录）。
#   _data\cache\{orig,anim,emblems}  运行缓存（cardrender 的默认路径也跟着改到这里）
#   _data\exports\                   临时导出 / 探测结果
#   _data\shots\                     预览与验收图
#   _data\cards\                     出包失败时的暂存
#   _data\backups\                   存档备份
#   _data\legacy\                    失效副本（frames/nations/旧 json…）
#   _data\logs\                      error.log / crash.log
DATA = CACHE
CARDS_OUT = DATA / 'cards'
LOGS = DATA / 'logs'

# 卡面渲染库（cardrender.render）读存档失败时按这个目录写 `render-save-error.log`；
# 发行包/别的工具 import cardrender 前没设的话它会退回 `<ROOT>\.tmp`。
os.environ.setdefault('EF27_LOG_DIR', str(LOGS))

# 2026-11-28 用户：**配置记忆先关闭**（不读也不写 settings.json），改为切到某卡种时套一套默认值。
#   Standard            = 没有真正的动效层 → 动效默认关
#   POTD / ShowTime / Epic = 静态底要么是黑的、要么会被动效压住 → 连「开动效时关静态背景」一起默认开
#   其余卡种            = 除「开动效时关静态背景」外全部默认开（保留静态底）
# 动效模式默认「背景（人物遮罩）」；「底纹只铺上半张」所有卡种默认开。
OPT_DEFAULT = {'half_bg': True, 'anim_on': True, 'anim_glow': True, 'hide_bg': False}

OPT_DEFAULTS = {
    'Standard': {'half_bg': True, 'anim_on': False, 'anim_glow': True, 'hide_bg': False},
    'Trending-POTD': {'half_bg': True, 'anim_on': True, 'anim_glow': True, 'hide_bg': True},
    'Highlight-ShowTime': {'half_bg': True, 'anim_on': True, 'anim_glow': True, 'hide_bg': True},
    'Epic': {'half_bg': True, 'anim_on': True, 'anim_glow': True, 'hide_bg': True},
}

ANIM_MODE_DEFAULT = '背景（人物遮罩）'

MONTHS = ('Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun',
          'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec')

CACHE_VER = 6               # 5 = 卡表多了 tool_card（自制卡/吹雪工坊 两范围），旧缓存自动作废

VERSION = '0.13'         # 球员工坊 / 内嵌卡面 GUI 版本（标题栏 / 以后加「关于」都用它）

# 2026-12-11 用户要求：暂时灰显「自制卡」范围（三件待办见项目根 TODO.md）。
# 清完待办改成 True 即可恢复按钮（自制卡的预览/拖动/出包代码都在，没删）。
# 球员工坊：自制卡范围启用（卡面重绘那边灰显是因为三件待办；这里要用自制卡的预览/拖缩/出包）
CUSTOM_SCOPE_ENABLED = False      # 吹雪工坊范围暂时灰显（用户 2026-12-11）

# 全局开关（2026-12-13 用户要求）：
#   True  = 左侧球员列表只列本工具创建的卡（app\data\components\card-*.json），
#           并且只允许修改这些卡（apply_data / delete_card / uninstall_face 都有守卫）；
#   False = 恢复旧行为：列表显示存档全部卡，写入不额外限制。
# 目前只支持本工具创建的球员修改：默认 True；要放开就改这里。
TOOL_CARD_EDIT_ONLY = True

# ── 界面开关（2026-11-30 用户要求：一个配置文件控制「动效影片/改动态背景」这一块显隐）──────
# 文件就在本目录（`work\ef27-card-redraw\ui-config.json`）；界面右上角「动效块」勾选框 / Ctrl+M
# 也能当场切换并写回这个文件。**文件里改的值在下次启动 GUI 时生效**（`ui_config()` 按 mtime 重载）。
#   movie_block = true    **屏蔽/隐藏**右栏「动效影片（只换 f02 主体动效 · 整期共享）」整块
#   movie_block = false   显示该块（**默认**；语义就是「block 它」= true 才挡掉）
#   hide_movie_toggle = true  **连右上角「隐藏动效块」勾选框一起藏掉**（这时只能改文件，Ctrl+M 仍可用）
# 预览动效、静态卡面、出包/还原都不受影响。
UI_CONFIG = APP / 'data' / 'ui-config.json'
COMPONENTS = APP / 'data' / 'components'      # 自制卡组件（本项目持久数据）
UI_DEFAULTS = {'movie_block': False, 'hide_movie_toggle': False}
_ui_cache = {'mtime': None, 'data': None}

# 选图对话框的默认目录。文件可改；相对路径按项目根解析（发行包里同样成立）。
RESOURCE_PATHS = APP / 'data' / 'resource-paths.json'
RESOURCE_ROOT = APP / 'data' / 'resources'
RESOURCE_DEFAULT = RESOURCE_ROOT / 'design_epic_bigtime_showtime_dist'
RESOURCE_SLOTS = ('f01', 'f04', 'f09', 'm01', 'm06', 'b01', 'b02', 'b07')


def resource_paths():
    """槽位 -> 默认选图目录；坏文件/缺项回退到 RESOURCE_DEFAULT/<槽位>。"""
    out = {s: RESOURCE_DEFAULT / s for s in RESOURCE_SLOTS}
    try:
        raw = json.loads(RESOURCE_PATHS.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return out
    if isinstance(raw, dict):
        for slot, value in raw.items():
            if not isinstance(value, str) or not value.strip():
                continue
            p = Path(value)
            if not p.is_absolute():
                p = PROJ / p
            out[str(slot).lower()] = p
    return out


def resource_dir(slot):
    """给选图对话框用的目录；不存在就返回 None（让 Tk 用系统默认）。"""
    p = resource_paths().get(str(slot).lower())
    if p and Path(p).is_dir():
        return str(p)
    fallback = RESOURCE_DEFAULT / str(slot).lower()
    return str(fallback) if fallback.is_dir() else None


def ui_config():
    """读界面开关；文件缺失/坏掉 → 用 `UI_DEFAULTS`，不抛异常。"""
    try:
        mtime = UI_CONFIG.stat().st_mtime_ns
    except OSError:
        return dict(UI_DEFAULTS)
    if _ui_cache['mtime'] == mtime and _ui_cache['data'] is not None:
        return dict(_ui_cache['data'])
    data = dict(UI_DEFAULTS)
    try:
        with UI_CONFIG.open('r', encoding='utf-8-sig') as f:
            raw = json.load(f)
        if isinstance(raw, dict):
            for key in UI_DEFAULTS:
                if key in raw:
                    data[key] = bool(raw[key])
    except (OSError, ValueError):
        pass
    _ui_cache['mtime'], _ui_cache['data'] = mtime, data
    return dict(data)


def ui_config_set(key, value):
    """改一个界面开关并写回 `ui-config.json`（保留 `_说明` 等其它键）。返回写后的字典。"""
    data = ui_config()
    data[key] = bool(value)
    doc = {'_说明': '卡面重绘界面开关。movie_block=true **屏蔽/隐藏**右栏「动效影片」块（选 USM/从库里选/出包并安装/'
                    '导出原片/已装包/还原动效包 全都不显示），false（默认）显示；'
                    'hide_movie_toggle=true **连右上角「隐藏动效块」勾选框一起隐藏**（只能改这个文件；Ctrl+M 仍可用），false（默认）显示该勾选框。'
                    '勾选框 / Ctrl+M 会写回 movie_block（勾上=屏蔽）。文件改动下次启动 GUI 生效；'
                    '预览用的动态背景（f02/f05/f10）不受影响。'}
    try:
        with UI_CONFIG.open('r', encoding='utf-8-sig') as f:
            raw = json.load(f)
        if isinstance(raw, dict):
            doc.update(raw)
    except (OSError, ValueError):
        pass
    doc[key] = bool(value)
    try:
        UI_CONFIG.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + '\n', 'utf-8')
    except OSError:
        pass
    _ui_cache['mtime'] = None
    _ui_cache['data'] = None
    return data

MODS = ROOT / 'game' / 'PesConsole' / 'Content' / 'Paks' / '~mods'

# 2026-11-27 实测：游戏会递归扫描 ~mods 的子目录，卡面包统一放这里，根目录不再堆 CF*
MODS_SUBDIR = 'CardFace'

SCOPES = ('自制卡', '吹雪工坊')   # 自制卡=本工具做的卡；吹雪工坊=原「自制卡」（作者的工坊卡）

# 卡种显示短名 + 固定顺序（和加卡器 `addcard.TYPE_LABEL / TYPE_ORDER` 同一套，方便对照）
TYPE_SHORT = {
    'Standard': 'Standard',
    'Legendary': 'Legendary',
    'Trending-POTW': 'POTW',
    'Trending-POTM': 'POTM',
    'Trending-POTS': 'POTS',
    'Trending-POTD': 'POTD',
    'Featured': 'Featured',
    'Epic': 'Epic',
    'Epic-BigTime': 'BigTime',
    'Highlight': 'Highlight',
    'Highlight-ShowTime': 'ShowTime',
}

TYPE_ORDER = list(TYPE_SHORT.values())

BG = '#14161c'

PANEL = '#1c1f27'

PANEL2 = '#232733'

FG = '#e6e8ee'

MUTED = '#8b90a0'

SEARCH_HINT = '搜索 名字 / 卡号 / 设计码 / 卡种 / 位置'

ACCENT = '#3d7eff'

OK = '#4ec97a'

WARN = '#e0a33a'

_PLACEHOLDERS = {}

class _Runner:
    """单线程按优先级跑后台任务（PIL/cue4parse 都是 GIL 密集，并发只会互相抢）。

    优先级数字小的先跑：
      0 = 用户插队（开/切动态背景，要立刻解码帧）
      1 = 静态预览（切卡、换图、出包前的重绘）
      2 = 低优先（动效层名字枚举之类可以等一下的）
    同一个优先级内部 FIFO，所以连点不同卡只会按点击顺序出图。
    """

    def __init__(self):
        self._q = queue.PriorityQueue()
        self._seq = 0
        self._lock = threading.Lock()
        self._thread = None

    def submit(self, prio, fn):
        with self._lock:
            self._seq += 1
            self._q.put((int(prio), self._seq, fn))
            if self._thread is None or not self._thread.is_alive():
                self._thread = threading.Thread(target=self._loop, daemon=True,
                                                name='redraw-jobs')
                self._thread.start()

    def _loop(self):
        while True:
            _prio, _seq, fn = self._q.get()
            try:
                fn()
            except Exception:              # noqa: BLE001  任务自己负责报错，别把线程打死
                pass
            except BaseException as exc:   # noqa: BLE001  SystemExit 之类也不能把队列线程带走
                # 2026-11-29：动效那边以前用 SystemExit 报「没导出到 xx.usm」，异常类型不是
                # Exception，会从 `_loop` 穿透 → 线程死、`_anim_pending` 永不设置 → 界面卡在
                # 「正在准备动态背景…」。这里兜底并记日志（调用方仍会自己处理 Exception）。
                try:
                    import traceback
                    LOGS.mkdir(parents=True, exist_ok=True)
                    with (LOGS / 'error.log').open('a', encoding='utf-8') as f:
                        f.write('\n[后台任务] 抛 %s\n' % type(exc).__name__)
                        f.write(traceback.format_exc())
                except OSError:
                    pass

_placeholder_font_obj = None

def _placeholder_font():
    """占位图上的中文：优先用游戏字体目录里的中文字体，退回系统雅黑。"""
    global _placeholder_font_obj
    if _placeholder_font_obj is None:
        from PIL import ImageFont
        for f in (STUDIO / 'src' / 'tools' / 'card-redraw' / '_data' / 'pc1000' / 'frames' / 'fonts' / 'eFootballSans-Bold.otf',
                  Path('C:/Windows/Fonts/msyhbd.ttc'), Path('C:/Windows/Fonts/msyh.ttc')):
            try:
                _placeholder_font_obj = ImageFont.truetype(str(f), 13)
                break
            except OSError:
                continue
        else:
            _placeholder_font_obj = ImageFont.load_default()
    return _placeholder_font_obj
