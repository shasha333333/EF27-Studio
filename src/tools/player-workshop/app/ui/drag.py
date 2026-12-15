# -*- coding: utf-8 -*-
"""卡面重绘 · 大图/小图/横版拖动缩放与画布显示（DragMixin）"""
from core import common as redraw_common   # noqa: F401  先设 sys.path / ROOT
from core.common import (  # noqa: F401
    PANEL,
)

import tkinter as tk  # noqa: E402
from tkinter import filedialog, messagebox, ttk  # noqa: E402

from cardrender import anim_preview  # noqa: E402
from cardrender import layers  # noqa: E402
from cardrender import preview  # noqa: E402
from cardrender import render  # noqa: E402
from PIL import Image, ImageTk  # noqa: E402


class DragMixin:
    # ------------------------------------------------------------ 大图拖动/缩放
    def _big_ready(self):
        """大图拖动：换过的 `_l` 和**原版 `_l`** 都能拖（2026-11-29 用户要求）。

        原版分支也吃 `layout['_l']`（`preview.compose_layers` 里两条已合成一条），所以不换图
        也能拖动/缩放；没换图但坐标动过时，`_do_build` 会用原版 `_l` 按当前 layout 重新构图写进容器。
        自制卡（工坊卡）同样能拖：它的原画在本地快照里，不看 `~mods`。
        """
        if '_l' in self.images:
            return True
        if not self.current:
            return False
        try:
            from core import shop as redraw_shop
            if redraw_shop.card_kind(self.current) == 'tool':
                return bool(redraw_shop.tool_layers(self.current).get('_l')
                            or redraw_shop.tool_layers(self.current).get('f01'))
            if redraw_shop.is_custom(self.current):
                return bool(redraw_shop.load_art(self.current).get('_l')
                            or redraw_shop.load_art(self.current).get('f'))
        except Exception:                  # noqa: BLE001
            pass
        try:
            if preview.fetch_orig(self.current).get('_l'):
                return True
        except Exception:                  # noqa: BLE001
            pass
        self._status('这张卡没有人物大图 `_l`（普卡只有小图 `_`），大图拖动用不了')
        return False

    def _big_press(self, event):
        if not self._big_ready():
            return
        if self._anim_job:                 # 动效在播：先停，否则两套绘制会互相覆盖
            self._stop_anim()
        self._drag = {'big': True, 'shift': bool(event.state & 0x0001),
                      'x': event.x, 'y': event.y, 'moved': False,
                      'start': dict(self.layout['_l'])}

    def _big_motion(self, event):
        if not self._drag or not self._drag.get('big'):
            return
        lay = self.layout['_l']
        k = 0.25 if self._drag['shift'] else 1.0      # Shift = 精细微调
        lay['dx'] = self._drag['start'].get('dx', 0) + (event.x - self._drag['x']) * k
        lay['dy'] = self._drag['start'].get('dy', 0) + (event.y - self._drag['y']) * k
        self._drag['moved'] = True
        self._big_seq += 1
        self._draw_big(30)                 # 合并 motion 事件，实时重画新版那一栏

    def _big_release(self, event):
        if not self._drag or not self._drag.get('big'):
            return
        moved = self._drag.get('moved')
        self._drag = None
        self._draw_big(0)
        if moved:                          # 松手后整卡重算一次（同步动效底座/小图/状态）
            self._request(soft=True)

    def _big_wheel(self, event):
        if not self._big_ready():
            return
        if self._anim_job:
            self._stop_anim()
        lay = self.layout['_l']
        step = 0.03 if event.delta > 0 else -0.03
        lay['zoom'] = max(0.3, min(3.0, lay.get('zoom', 1.0) + step))
        self._big_seq += 1
        self._draw_big(0)
        self._big_touch(350)               # 停手 350ms 再整卡重算（只重画新版的话底座还在旧位置）

    def _big_reset(self, event):
        """双击大图：人物 _l 的缩放/位移回默认（影响出包位置，和「还原这张卡」无关）。"""
        if not self._big_ready():
            return
        if self._anim_job:
            self._stop_anim()
        self.layout['_l'] = self._layout_default()['_l']
        self._big_seq += 1
        self._draw_big(0)
        self._request(soft=True)

    def _big_touch(self, delay=350):
        if self._big_job:
            self.root.after_cancel(self._big_job)
        self._big_job = self.root.after(int(delay), self._big_commit)

    def _big_commit(self):
        self._big_job = None
        self._request(soft=True)

    def _draw_big(self, delay=30):
        """拖动中的实时预览：只重画新版那一栏再和缓存的原版拼起来（不跑整张 compare）。"""
        if self._canvas_job is not None:
            return
        self._canvas_job = self.root.after(max(0, int(delay)), self._draw_big_now)

    def _draw_big_now(self):
        self._canvas_job = None
        cid = self.current
        if not cid or self._before_img is None:
            return
        try:
            from core import shop as redraw_shop
            layout = {k: dict(v) for k, v in self.layout.items()}
            if redraw_shop.card_kind(cid) == 'tool':
                _before, after = redraw_shop.tool_compare(cid, self.images, layout=layout)
                if after is None:
                    return
            elif redraw_shop.is_custom(cid):
                # 自制卡：和松手后同一个函数（拖的是原图：先适配再取景）
                after = redraw_shop.preview_after(cid, self.images, layout=layout)
            else:
                orig = preview.fetch_orig(cid)
                after = preview.compose_layers(orig, dict(self.images), card_id=cid,
                                               full=True, layout=layout)
            self._after_img = after
            if redraw_shop.card_kind(cid) == 'tool':
                try:
                    person = self.images.get('_l')
                    self._person_alpha_new = (preview.person_mask(
                        cid, image=person, layout=layout) if person
                        else self._person_alpha)
                except Exception:         # noqa: BLE001
                    pass
            self._pair = preview.pair_of(self._before_img, after)
            self._show(self._pair)
        except Exception as exc:           # noqa: BLE001
            self._log_error(exc)
            self._status('大图预览失败：%s（详见 error.log）' % exc)

    def _small_press(self, event):
        self._drag = {'shift': bool(event.state & 0x0001), 'x': event.x, 'y': event.y,
                      'start': dict(self.layout['_'])}

    def _small_motion(self, event):
        if not self._drag:
            return
        lay = self.layout['_']
        dx = event.x - self._drag['x']
        dy = event.y - self._drag['y']
        if self._drag['shift']:
            lay['fill_dx'] = self._drag['start'].get('fill_dx', 0) + dx
            lay['fill_dy'] = self._drag['start'].get('fill_dy', 0) + dy
        else:
            lay['dx'] = self._drag['start'].get('dx', 0) + dx
            lay['dy'] = self._drag['start'].get('dy', 0) + dy
        # 联动：横版格的坐标虽然被抄过去了，但以前**没叫它重画**——只有松手
        # （`_small_release`）和滚轮/复位才刷横版，所以「从横版拖」两边同时动、
        # 「从小图拖」横版要等松手才跟上（2026-11-29 用户报的"延迟"就是这个）。
        linked = self._mirror_layout('_')
        self._refresh_small()
        if linked:
            self._refresh_land(16)

    def _small_release(self, event):
        # 只重画小图：小图布局不影响整卡预览，跑 _request() 会先把两张图都换成
        # 「加载中」占位（看起来就是闪一下），拖动/滚轮时特别频繁。
        self._drag = None
        self._refresh_small(0)
        if self._mirror_layout('_'):
            self._refresh_land(0)

    def _small_wheel(self, event):
        lay = self.layout['_']
        key = 'fill_zoom' if (event.state & 0x0001) else 'zoom'
        lay[key] = max(0.3, min(3.0, lay.get(key, 1.0) + (0.05 if event.delta > 0 else -0.05)))
        linked = self._mirror_layout('_')
        self._refresh_small(0)
        if linked:
            self._refresh_land(0)

    def _small_reset(self, event):
        """双击小图：只复位小图（人物 + 背景），不动整卡/已装 mod。"""
        self.layout['_'] = self._layout_default()['_']
        linked = self._mirror_layout('_')
        self._refresh_small(0)
        if linked:
            self._refresh_land(0)

    def _refresh_small(self, delay=16):
        """小图重绘：用 after 合并事件，拖动时最多约 60fps 一次，避免重画几十次/闪烁。

        `delay=0` 用于一次性动作（松手、滚轮、换背景、复位），立刻画。
        """
        if not self.current:
            return
        self._small_seq += 1          # 布局变了：后台按旧布局算出来的小图作废
        if self._small_job is not None:
            return
        self._small_job = self.root.after(max(0, int(delay)), self._draw_small)

    def _draw_small(self):
        self._small_job = None
        if not self.current:
            return
        try:
            from core import shop as redraw_shop
            if redraw_shop.is_custom(self.current):
                # 自制卡：小图走 `redraw_shop.small_preview`（官方 face.small_canvas + layout）
                try:
                    fill = self._small_fill()
                except Exception:             # noqa: BLE001
                    fill = None
                img = redraw_shop.small_preview(self.images, self.current,
                                                layout=self.layout, fill=fill)
            else:
                img = preview.small_preview(self.current, self.images.get('_'),
                                            layout=self.layout, fill=self._small_fill())
            self._show_small(img)
        except Exception as exc:          # noqa: BLE001  小图失败别静默
            self._small_fail = exc
            self._log_error(exc)
            self._status('小图生成失败：%s（详见 error.log）' % exc)

    def _show(self, image):
        from PIL import ImageTk
        self._photo = ImageTk.PhotoImage(image)
        self.canvas.configure(image=self._photo)

    def _show_small(self, image):
        from PIL import ImageTk
        if image is None:
            self.small_canvas.configure(image='')
            self._small_photo = None
            return
        self._small_photo = ImageTk.PhotoImage(image)
        self.small_canvas.configure(image=self._small_photo)

    def _land_unit(self):
        """显示像素 → 小图布局单位（180 空间）的换算。

        画布是 1.5×（270×180），方框在渲染里宽 168（= 112×1.5）；1 个显示像素
        = 1/显示倍率 个渲染像素 = `180/168/倍率` 个布局单位——这样拖动人像才跟手 1:1。
        """
        x0, y0, x1, y1 = preview.land_window(preview.LAND)
        bw = max(1, x1 - x0)
        return (180.0 / float(bw)) / max(1.0, self._land_scale())

    def _mirror_layout(self, src='land'):
        """联动开关（默认开）：把一边的 zoom/dx/dy 抄到另一边。返回是否抄了。"""
        try:
            linked = bool(self.land_link.get())
        except Exception:                 # noqa: BLE001
            linked = True
        if not linked:
            return False
        a = self.layout.get(src)
        b = self.layout.get('_' if src == 'land' else 'land')
        if not a or not b:
            return False
        for k in ('zoom', 'dx', 'dy'):
            b[k] = a[k]
        return True

    def _land_press(self, event):
        if not self.current or 'land' not in self.layout:
            return
        self._land_drag = {'x': event.x, 'y': event.y, 'start': dict(self.layout['land'])}

    def _land_motion(self, event):
        d = self._land_drag
        if not d:
            return
        k = self._land_unit()
        lay = self.layout['land']
        lay['dx'] = d['start'].get('dx', 0) + (event.x - d['x']) * k
        lay['dy'] = d['start'].get('dy', 0) + (event.y - d['y']) * k
        linked = self._mirror_layout('land')
        self._refresh_land(16)
        if linked:
            self._refresh_small(16)     # 两边同延迟，避免一边 16 ms 一边 30 ms 的错位感

    def _land_release(self, event):
        if not self._land_drag:
            return
        self._land_drag = None
        self._refresh_land(0)
        if self._mirror_layout('land'):
            self._refresh_small(0)

    def _land_wheel(self, event):
        lay = self.layout.get('land')
        if not lay:
            return
        step = 0.05 if event.delta > 0 else -0.05
        lay['zoom'] = max(0.3, min(3.0, lay.get('zoom', 1.0) + step))
        linked = self._mirror_layout('land')
        self._refresh_land(0)
        if linked:
            self._refresh_small(0)

    def _land_reset(self, event):
        """双击横版：横版坐标复位（联动常开，小图 `_` 跟着一起复位）。"""
        if 'land' not in self.layout:
            return
        self.layout['land'] = dict(self._layout_default()['land'])
        linked = self._mirror_layout('land')
        self._refresh_land(0)
        if linked:
            self._refresh_small(0)
        self._status('横版人像已复位（联动常开：小图 `_` 一起复位）')

    def _land_scale(self):
        """显示倍率（`1×` / `1.5×`）：只影响显示；渲染画布固定 270×180（原生 180×120 的 1.5 倍）。"""
        try:
            return max(1.0, float(str(self.land_zoom.get()).rstrip('×x')))
        except Exception:                 # noqa: BLE001
            return 1.0

    def _land_display(self, image):
        z = self._land_scale()
        if z <= 1.0:
            return image
        from PIL import Image
        return image.resize((int(image.width * z), int(image.height * z)), Image.NEAREST)

    def _show_land(self, image):
        if self.land_canvas is None:
            return
        from PIL import ImageTk
        self._land_photo = ImageTk.PhotoImage(self._land_display(image))
        self.land_canvas.configure(image=self._land_photo)

    # ------------------------------------------------------------ 横版列表卡预览（官方 3:2，常显在主界面）
    def _land_image(self):
        """按当前卡 + 当前换的 `_` 出横版图。

        官方卡：`m01` 背景 → `b02` → `f01`，右侧 112×112 方框（`preview.land_preview`）。
        自制卡：工坊设计是**把小图 `_` 非等比拉伸填满横版**，所以这里也照抄（会有纵向拉伸）。
        """
        if not self.current:
            return None
        from core import shop as redraw_shop
        if redraw_shop.card_kind(self.current) == 'tool':
            return redraw_shop.tool_land_preview(self.images, self.current, layout=self.layout)
        if redraw_shop.is_custom(self.current):
            imgs = {k: v for k, v in self.images.items() if k in ('f', '_l', '_')}
            return redraw_shop.land_preview(imgs, self.current, layout=self.layout)
        return preview.land_preview(self.current, self.images.get('_'), layout=self.layout)

    def _refresh_land(self, delay=120):
        """常显格：`delay` 合并连续事件（切卡连点只算最后一张）。

        以前只在 `_land_job is None` 时才排：拖动中若已挂着一个 `_poll` 排的 120 ms 刷新，
        拖动的 16 ms 请求会被直接吃掉（最坏 120 ms 才动一下）。现在**更小的 delay 可以
        取消并提前**已有的任务；同等或更慢的请求仍然合并（不会把定时器一直往后推）。
        """
        if self.land_canvas is None:
            return
        delay = max(0, int(delay))
        if self._land_job is not None:
            if delay >= (self._land_delay if self._land_delay is not None else 0):
                return
            try:
                self.root.after_cancel(self._land_job)
            except Exception:              # noqa: BLE001
                pass
        self._land_delay = delay
        self._land_job = self.root.after(delay, self._draw_land)

    def _draw_land(self):
        self._land_job = None
        self._land_delay = None
        if self.land_canvas is None:
            return
        try:
            img = self._land_image()
        except Exception as exc:          # noqa: BLE001
            self._log_error(exc)
            self._status('横版预览失败：%s（详见 error.log）' % exc)
            return
        if img is None:
            self._status('这张卡没有可用的 `_` 小图，横版预览画不了')
            return
        self._land_img = img
        self._show_land(img)

    def _save_land(self):
        if self._land_img is None:
            self._draw_land()
        if self._land_img is None:
            return
        folder = self._out_dir()
        folder.mkdir(parents=True, exist_ok=True)
        # 渲染画布是 1.5×（270×180），保存按**原生 180×120** 缩回，方便直接对照容器纹理
        img = self._land_img
        native = preview.LAND_UNIT
        if img.size != native:
            img = img.resize(native, Image.LANCZOS)
        path = folder / ('land_%s.png' % self.current)
        img.save(path)
        self._status('横版图已保存（原生 %d×%d）：%s' % (native[0], native[1], path))
