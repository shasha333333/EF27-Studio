# -*- coding: utf-8 -*-
"""卡面重绘 · GUI 入口（2026-11-29 拆文件后的薄壳）。

选卡 → 看「原版 / 新版」对比 → 给 f01 / `_l` / `_`（可选 f09）换图 → 实时预览 → 出 ~mods 包。

按职责分文件，改哪块看哪个：
  ui_layout.py       **界面（唯一创建控件的地方）**：主窗口全部控件、ttk 样式、槽位行、动效块
  redraw_common.py   路径 / 颜色 / 卡种短名 / 默认选项 / `_Runner` / 占位图字体 / ui-config
  redraw_cards.py    卡表（`load_cards`）+ `replace` 三态 + 名字兜底 + 磁盘缓存
  redraw_panels.py   选卡区 UI、搜索/卡种/位置筛选、槽位状态、状态栏（PanelsMixin）
  redraw_slots.py    槽位选图、日期角标、布局默认值/复位（SlotsMixin）
  redraw_drag.py     大图 / 小图 / 横版拖动缩放与显示（DragMixin）
  redraw_preview.py  预览调度、动效播放（PreviewMixin）
  redraw_build.py    出包 / 安装 / 还原（BuildMixin）
  redraw_movie.py    动效影片（整期共享）换片入口（MovieMixin）

本文件只做 `App` 组合 + `main()`；**`App` 仍是唯一对外的类**（脚本/测试照旧 `import redraw_ui`）。

启动：`& .\\python\\python.exe -B work\\ef27-card-redraw\\redraw_ui.py`
"""
import sys

import redraw_common  # noqa: F401  先设 sys.path / ROOT
from redraw_common import SCOPES, VERSION, _Runner  # noqa: F401

import tkinter as tk  # noqa: E402
from tkinter import messagebox  # noqa: E402,F401  （兼容旧脚本：redraw_ui.messagebox）

from redraw_build import BuildMixin  # noqa: E402
from redraw_cards import load_cards  # noqa: E402,F401
from redraw_drag import DragMixin  # noqa: E402
from redraw_movie import MovieMixin  # noqa: E402
from redraw_panels import PanelsMixin  # noqa: E402
from redraw_preview import PreviewMixin  # noqa: E402
from redraw_slots import SlotsMixin  # noqa: E402


class App(PanelsMixin, SlotsMixin, DragMixin, PreviewMixin, BuildMixin, MovieMixin):
    def __init__(self, root):
        self.root = root
        self.cards = load_cards()
        self.current = None
        self.images = {}          # 槽位 -> 图片路径
        self.layout = self._layout_default()   # 当前卡的小图布局（按卡记，见 _layouts）
        self._layouts = {}        # 卡号 -> 布局：切卡各记各的，别把 A 卡的缩放带到 B 卡
        self._small_seq = 0       # 小图代次：布局一改，旧请求算出来的小图就作废
        self._small_job = None    # 小图重绘的 after id（合并拖动/滚轮事件）
        self._big_seq = 0         # 大图（人物 _l）布局代次，作用同上
        self._canvas_job = None   # 大图拖动实时重绘的 after id
        self._big_job = None      # 大图滚轮后「停手再整卡重算」的 after id
        self._drag = None
        self._photo = None
        self._small_photo = None
        # 横版列表卡（官方 3:2）预览：直接挂在主界面右栏，跟着选卡/换 `_` 自动刷新
        self.land_canvas = None
        self._land_photo = None
        self._land_img = None
        self._land_job = None
        self._land_delay = None      # 已排任务用的 delay（更小的请求可以取消提前）
        self._land_drag = None
        self._small_fail = None      # 小图生成异常（状态栏提示，别再静默空白）
        self._pending = None
        self._jobs = 0
        self._runner = _Runner()
        self._static_cid = None     # 静态预览已经画好的那张卡（动效必须等它）
        self._ctype = ''            # 当前卡的卡种（Standard / Trending-POTD / …）
        # 配置记忆已关闭：只记「当前界面这套选项属于哪个卡种」，用来判断切卡种要不要套默认值
        self._opt_type = None
        self._anim_want = False     # 用户要动效，但静态还没画好 → 排队等 _poll 触发
        self._anim_names_pending = None   # 后台枚举完的动效层名，等 _poll 塞进下拉
        self._anim_names_cid = None       # 上述层名属于哪张卡（动效开播前要等它就绪）
        self.rows = {}
        self.dirty = set()        # 有改动、还没成功出包的卡号（卡表里带 ● 标记，可「只看已修改」）
        self.movie_dirty = False  # 选了新影片但还没装进 ~mods（出包时自动一起装）
        self.movie_usm = None
        # 动态背景（USM 动效层）
        self._pair = None
        self._before_img = None
        self._after_img = None
        self._under_img = None      # 只有底纹+人物的底座（动效叠在它上面，再重画卡框/文字）
        self._before_under = None   # 原版底座（原版也要播动效）
        self._anim_raw = []
        self._anim_idx = 0
        self._anim_job = None
        self._anim_pending = None
        self._anim_loading = False
        self._anim_key = None
        self._person_alpha = None
        self._person_alpha_new = None   # 换过 _l 后的遮罩（动效按它合成，别用原人物的）
        self._anim_over = []
        self._build_ui()
        self._refresh_filter_values()   # 卡种/位置下拉只列存档里真有的值
        self._fill_tree('')


def main():
    if '--version' in sys.argv:
        print('ef27 卡面重绘 v%s' % VERSION)
        return 0
    root = tk.Tk()
    try:
        app = App(root)                      # 卡表 = 存档读取，在 __init__ 里
    except SystemExit as exc:                # 存档缺失/索引缺失这类明确错误：弹窗说清楚，别只留控制台
        if str(exc):
            messagebox.showerror('卡面重绘', str(exc))
        root.destroy()
        raise
    root.mainloop()
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except Exception:                          # noqa: BLE001
        import traceback
        redraw_common.LOGS.mkdir(parents=True, exist_ok=True)
        (redraw_common.LOGS / 'crash.log').write_text(traceback.format_exc(), 'utf-8')
        raise
