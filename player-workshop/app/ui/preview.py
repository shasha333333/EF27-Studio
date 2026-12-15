# -*- coding: utf-8 -*-
"""卡面重绘 · 预览调度与动效播放（PreviewMixin）"""
import os
from core import common as redraw_common   # noqa: F401  先设 sys.path / ROOT
from core.common import (  # noqa: F401
    _PLACEHOLDERS,
    _placeholder_font,
    MUTED,
    PANEL,
)

import tkinter as tk  # noqa: E402
from tkinter import filedialog, messagebox, ttk  # noqa: E402

from cardrender import anim_preview  # noqa: E402
from cardrender import layers  # noqa: E402
from core import shop as redraw_shop  # noqa: E402
from cardrender import preview  # noqa: E402
from cardrender import render  # noqa: E402
from PIL import Image, ImageTk  # noqa: E402


class PreviewMixin:
    # ------------------------------------------------------------ 预览
    def _request(self, refetch=False, soft=False):
        """重算整卡对比预览。

        `soft=True`：拖动大图松手 / 滚轮停手后用——不贴「加载中」占位图，
        直接把算好的图换上去（否则每拖一次就闪一下）。
        """
        cid = self.current
        if not cid:
            return
        self._static_cid = None
        if soft:
            self._status('正在更新预览…')
        else:
            if redraw_shop.is_custom(cid):
                self._status('正在生成预览…')
            else:
                self._status('正在生成预览…（首次要导出原版层，约 3~4 秒）')
            self._show_loading('正在重新导出原版层…' if refetch else '正在生成预览…')
            self._show_small_loading('重新导出中…' if refetch else '加载中…')
            self._show_land_loading('重新导出中…' if refetch else '加载中…')
        self._jobs += 1
        job = self._jobs
        small_seq = self._small_seq     # 小图布局代次：请求期间被拖动/滚轮改过就丢弃旧小图
        big_seq = self._big_seq         # 大图布局代次：拖动/滚轮改过就丢弃旧对比图
        images = dict(self.images)
        layout = {k: dict(v) for k, v in self.layout.items()}
        # Tk 变量只能在主线程读；先取好再进线程。背景解析（m01/f01 可能要导出）
        # 放到 worker 里做，别在切卡时卡住主线程。
        small_choice = self.fill_var.get() if hasattr(self, 'fill_var') else '透明'
        preview.HALF_BG = bool(self.half_bg.get())
        # 日期角标也是全局开关（render.DATE_TEXT），主线程取值后 worker 读模块变量
        try:
            from cardrender import render as _r
            dv = self._date_value()
            # 三个框非法时保留上一次有效日期，别因为切卡/刷新把它清掉
            if not dv and (self.date_day.get().strip() or self.date_year.get().strip()):
                dv = _r.DATE_TEXT
            _r.DATE_TEXT = dv
        except Exception:                 # noqa: BLE001
            pass
        # 「开动效时关静态底」：卡种默认值来自 skip-static-bg.json（preview.skip_static_for），
        # GUI 里的勾选框只覆盖当前这张卡；POTD / Legendary 的特殊规则也写在那份文件里。
        preview.SKIP_STATIC_BG = bool(self.anim_on.get() and self.hide_bg.get())
        # 动效默认不开：不播动效时连「动效底座」都不算，省一次 compose_layers
        want_anim = bool(self.anim_on.get())

        def work():
            if job != self._jobs:
                return
            try:
                kind = redraw_shop.card_kind(cid)
                if getattr(self, '_draft', None) and hasattr(self, '_draft_id') \
                        and str(cid) == str(self._draft_id()):
                    # 草稿：预览类别跟“来源卡”走（用户 2026-12-13 定）
                    try:
                        _src_kind, src_id = self._draft.card_face_source()
                    except Exception:         # noqa: BLE001
                        src_id = None
                    if src_id:
                        kind = redraw_shop.card_kind(src_id)
                if kind != 'tool' and not redraw_shop.PREVIEW_ENABLED.get(kind, False):
                    # 官方 / 吹雪工坊：本轮先禁用，统一占位，避免误走错链
                    shot = redraw_shop._placeholder((240, 340))
                    pair = preview.pair_of(shot, shot, (240, 340), None)
                    small = redraw_shop._placeholder((180, 180))
                    self._pending = (job, cid, (pair, small, shot, shot, None,
                                                None, small_seq, big_seq, None, None))
                    return
                if redraw_shop.card_kind(cid) == 'tool':
                    # 本工坊卡：官方堆叠 + ~mods\CardFace 资源（不吹雪/不官方）
                    before, after = redraw_shop.tool_compare(cid, images, layout=layout)
                    if before is None:
                        before = after = redraw_shop._placeholder((240, 340))
                    pair = preview.pair_of(before, after, (240, 340), None)
                    small = redraw_shop.tool_small_preview(images, cid, layout=layout)
                    under, before_under = redraw_shop.tool_under(cid, images, layout=layout)
                    mask_new = mask_old = None
                    if want_anim:
                        try:
                            mask_old = preview.person_mask(cid)
                            person = images.get('_l')
                            mask_new = (preview.person_mask(cid, image=person, layout=layout)
                                        if person else mask_old)
                        except Exception:     # noqa: BLE001
                            mask_new = mask_old = None
                    self._pending = (job, cid, (pair, small, before, after, under,
                                                before_under, small_seq, big_seq,
                                                mask_new, mask_old))
                    return
                if redraw_shop.is_custom(cid):
                    before, after = redraw_shop.compare(cid, images, layout=layout)
                    pair = preview.pair_of(before, after, (240, 340), None)
                    small = redraw_shop.small_preview(images, cid, layout=layout)
                    # 动效底座 / 遮罩：自制卡也按官方语义造（原画映射成官方槽位），能播就和官方一样播
                    under = before_under = mask_new = mask_old = None
                    if want_anim:
                        try:
                            orig = redraw_shop.orig_map(cid)
                            ov = redraw_shop.over_map(images)
                            if orig:
                                under = preview.compose_layers(orig, ov, card_id=cid,
                                                               text=False, full=False, layout=layout)
                                before_under = preview.compose_layers(orig, {}, card_id=cid,
                                                                      text=False, full=False, date=False)
                                person = images.get('_l') or orig.get('_l')
                                if person:
                                    mask_new = preview.person_mask(cid, image=person, layout=layout)
                                if orig.get('_l'):
                                    mask_old = preview.person_mask(cid, image=orig.get('_l'))
                        except Exception:            # noqa: BLE001  动效底座失败不影响静态预览
                            under = before_under = mask_new = mask_old = None
                    self._pending = (job, cid, (pair, small, before, after, under,
                                                before_under, small_seq, big_seq,
                                                mask_new, mask_old))
                    return
                if refetch:
                    preview.fetch_orig(cid, refetch=True)
                _before, _after, pair = preview.compare(cid, images, None, layout=layout)
                if job != self._jobs:
                    return
                # 小图和动效底座都是「可选件」：任何一个挂了都不能让主预览停在加载图
                small = None
                self._small_fail = None
                try:
                    small_fill = self._resolve_fill(cid, small_choice, images)
                    small = preview.small_preview(cid, images.get('_'), layout=layout,
                                                  fill=small_fill)
                except Exception as exc:     # noqa: BLE001
                    # 以前这里是 `pass`：face.small_canvas 少参数抛 TypeError 被吞掉，
                    # 小图一直空白还看不到任何线索。现在记 error.log + 状态栏。
                    self._small_fail = exc
                    self._log_error(exc)
                    small = None
                # 动效预览的底座：只有「底纹 + 人物」，不画卡框/文字/星级，
                # 这样每帧合成完还能把卡框和文字重新画在最上层（游戏里的层序）。
                # 只有真的要播动效才做，纯静态预览跳过。
                under = None
                before_under = None
                mask_new = None
                mask_old = None
                if want_anim:
                    try:
                        orig = preview.fetch_orig(cid)
                        if orig.get('_l'):
                            under = preview.compose_layers(orig, images, card_id=cid,
                                                           text=False, full=False, layout=layout)
                            # 原版底座：不换图、**不叠自绘日期**（date=False），但和预览开关
                            # （关静态底/半张）同步。漏了 date=False 会让原版栏在动效预览里
                            # 也画出新日期（2026-11-29 用户报「原图预览的日期也被改掉」）。
                            before_under = preview.compose_layers(
                                orig, {}, card_id=cid, text=False, full=False, date=False)
                            # 两个遮罩：新版用**换过的** `_l`（含拖动/缩放），原版用原 `_l`。
                            # 以前两栏共用原版遮罩 → 换图后动效按旧轮廓合成，留下旧人物影子（T12）。
                            mask_new = preview.person_mask(
                                cid, image=(images.get('_l') or orig.get('_l')), layout=layout)
                            mask_old = preview.person_mask(cid)
                    except Exception:        # noqa: BLE001
                        under = None
                        before_under = None
                        mask_new = None
                        mask_old = None
                self._pending = (job, cid, (pair, small, _before, _after, under,
                                            before_under, small_seq, big_seq,
                                            mask_new, mask_old))
            except Exception as exc:            # noqa: BLE001
                self._pending = (job, cid, exc)

        self._runner.submit(1, work)
        self.root.after(60, self._poll)

    def _poll(self):
        self._consume_anim()
        # 后台枚举出来的动效层名（低优先级任务）：回主线程再塞下拉
        names_pending = self._anim_names_pending
        if names_pending:
            self._anim_names_pending = None
            nj, ncid = names_pending[0], names_pending[1]
            if nj == self._jobs and ncid == self.current:
                self._apply_anim_names(*names_pending[2:])
        pending = self._pending
        if not pending:
            self.root.after(60, self._poll)
            return
        self._pending = None
        job, cid, result = pending
        if job != self._jobs:
            self.root.after(10, self._poll)
            return
        if isinstance(result, Exception):
            self._log_error(result)
            self._status('预览失败：%s（详见 error.log）' % result)
            if self._pair is not None:      # 别停在加载占位图上
                self._show(self._pair)
        else:
            pair, small, before, after, under, before_under, small_seq, big_seq, \
                mask_new, mask_old = result
            # 原版那栏（before / before_under）不含布局，什么时候都能用
            self._before_img = before
            self._before_under = before_under
            if mask_new is not None:
                self._person_alpha_new = mask_new
            if mask_old is not None:
                self._person_alpha = mask_old
            # 小图布局在请求期间被改过（拖动/滚轮/换背景/复位）→ 这张是旧布局算的，
            # 丢掉别覆盖；_draw_small() 已经画了新的。
            if small_seq == self._small_seq:
                self._show_small(small)
                if small is None and self._small_fail is not None:
                    self._status('小图生成失败：%s（详见 error.log）' % self._small_fail)
            # 大图布局（人物 _l）在请求期间被拖动/滚轮改过 → 对比图和动效底座都是旧位置，
            # 别覆盖正在看的那张；松手/停手时会再发一次 soft 请求重算。
            stale_big = big_seq != self._big_seq
            if stale_big:
                self._status('预览已更新')
            else:
                self._pair = pair
                self._after_img = after
                self._under_img = under
                self._show(pair)
                self._status('预览已更新')
            if not stale_big:
                self._static_cid = cid      # 静态先出图，动效只在这之后开跑
                if self.anim_on.get() or self._anim_want:
                    self._anim_want = False
                    if self._anim_raw:
                        self._tick()
                    else:
                        self._start_anim()
            self._refresh_land(120)         # 横版格跟着换卡/换图刷新
        self.root.after(60, self._poll)

    def _show_loading(self, text='正在生成预览…'):
        """先把预览区换成占位图（240×340，跟成品同尺寸，不会跳版）。

        2026-11-28 待办 11：切卡后旧图一直挂着，直到新图算完才换 → 看着像「改了没生效」。
        """
        from PIL import Image, ImageDraw
        key = ('loading', text)
        im = _PLACEHOLDERS.get(key)
        if im is None:
            im = Image.new('RGB', (240, 340), (28, 31, 39))
            d = ImageDraw.Draw(im)
            d.text((120, 162), text, anchor='mm', fill=(150, 156, 172),
                   font=_placeholder_font())
            _PLACEHOLDERS[key] = im
        self._show(im)

    def _show_small_loading(self, text='加载中…'):
        """小图（180×180 `_`）也进加载态——切卡时它比主图更快被替换，不能只换主图。"""
        from PIL import Image, ImageDraw
        key = ('small-loading', text)
        im = _PLACEHOLDERS.get(key)
        if im is None:
            im = Image.new('RGB', (180, 180), (28, 31, 39))
            ImageDraw.Draw(im).text((90, 90), text, anchor='mm', fill=(150, 156, 172),
                                    font=_placeholder_font())
            _PLACEHOLDERS[key] = im
        self._show_small(im)

    def _show_land_loading(self, text='加载中…'):
        """横版格也要进加载态——切卡时它跟小图一样会先闪一下旧图（2026-11-29 用户报）。"""
        from PIL import Image, ImageDraw
        key = ('land-loading', text)
        im = _PLACEHOLDERS.get(key)
        if im is None:
            w, h = preview.LAND
            im = Image.new('RGB', (w, h), (28, 31, 39))
            ImageDraw.Draw(im).text((w // 2, h // 2), text, anchor='mm',
                                    fill=(150, 156, 172), font=_placeholder_font())
            _PLACEHOLDERS[key] = im
        self._show_land(im)

    def _apply_anim_names(self, names, bg, ov):
        """后台枚举完的动效层名回主线程：塞下拉、选默认层；若用户已开动效就起播。"""
        self.anim_layer_box.configure(values=names)
        cur = self.anim_layer.get()
        if cur not in names:
            self._anim_key = None
            self.anim_layer.set(bg or anim_preview.pick(names) or '')
        self._anim_names_cid = self.current      # 标记「这张卡的层名已经就绪」
        # 选了替换影片时，即使这张卡没有动效层也要起播（新版用片子、原版空着）
        if (self.anim_on.get() or self._anim_want) and (self.anim_layer.get()
                                                        or getattr(self, 'movie_usm', None)):
            self._anim_want = True
            if self._static_cid == self.current:
                self._anim_want = False
                self._start_anim()

    # ------------------------------------------------------------ 动态背景
    def _anim_key_of(self):
        """动效缓存键：卡 + 层 + **选中的替换影片**（换片/换文件要重新解码）。"""
        movie = getattr(self, 'movie_usm', None)
        sig = None
        if movie:
            try:
                import os
                st = os.stat(movie)
                sig = (str(movie), int(st.st_size), int(st.st_mtime_ns))
            except OSError:
                sig = (str(movie), 0, 0)
        return (self.current, self.anim_layer.get(), sig)

    def _on_anim_toggle(self):
        # 动效配置不进记忆：这里只按当前选择重建预览
        # 静态出图后 _poll 才会去解码帧——所以这里只记「想要动效」
        if self.anim_on.get():
            self._anim_want = True
        self._request()
        if not self.anim_on.get():
            self._anim_want = False
            self._stop_anim()

    def _on_anim_change(self):
        if self.anim_on.get():
            self._anim_want = True
            self._start_anim()

    def _start_anim(self):
        movie = getattr(self, 'movie_usm', None)
        if self._ctype == 'Standard' and not movie:      # 普卡没有真正的动效层，一律不播
            self.anim_on.set(False)
            self._anim_want = False
            return
        if self._anim_names_cid != self.current and not movie:
            # 动效层列表还在后台枚举（或刚切卡）：先记「想要」，等 _apply_anim_names 再来
            self._anim_want = True
            return
        layer = self.anim_layer.get()
        if not self.current or (not layer and not movie):
            self._status('这张卡没有动效层')
            self.anim_on.set(False)
            preview.SKIP_STATIC_BG = False
            self._request()
            return
        if self._static_cid != self.current:
            # 静态预览还没出来：别抢跑，等 _poll 画完再解码（否则会拿上一张的底座合成）
            self._anim_want = True
            return
        key = self._anim_key_of()
        if key == self._anim_key and (self._anim_raw or self._anim_loading):
            if self._anim_raw:
                self._tick()
            return
        self._anim_key = key
        self._anim_raw = []
        self._anim_loading = True
        self._status('正在准备动态背景（首次要导出 usm，约 2~4 秒）…')
        # Tk 变量只能在主线程读：先取好再进后台（从工作线程读 `.get()` 会抛
        # 「main thread is not in main loop」，以前是隐性 UB）
        cid = self.current
        glow = bool(self.anim_glow.get())

        def work():
            if key != self._anim_key:
                return
            try:
                frames, cached = [], True
                if layer:
                    try:
                        frames, cached = anim_preview.frames(layer)
                    except Exception:         # noqa: BLE001
                        # 本工坊卡的 anim_layer 可能是设计级占位层，取不到时别拖累已选影片
                        if not movie:
                            raise
                        frames, cached = [], True
                movie_frames, movie_cached = [], True
                if movie:
                    # 选中的替换影片：解成帧后当**新版**的背景层（原版仍播原有层）
                    movie_frames, movie_cached = anim_preview.frames_from_file(movie)
                # 两套遮罩：新版用「换过的 _l」（含拖动/缩放），原版用原 _l。
                # 换图后仍用原版遮罩 → 动效按旧人物轮廓合成，旧人物会留下影子（T12）。
                alpha_old = self._person_alpha
                alpha_new = self._person_alpha_new
                try:
                    if alpha_old is None:
                        alpha_old = preview.person_mask(cid)
                except Exception:         # noqa: BLE001
                    alpha_old = None
                # 本工坊卡拖动后遮罩必须按**当前 layout** 重算；
                # 否则动效仍按旧人物轮廓抠像，画面上会留下一个人形遮罩。
                if redraw_shop.card_kind(cid) == 'tool':
                    try:
                        alpha_old = preview.person_mask(cid)
                        img_l = self.images.get('_l')
                        alpha_new = (preview.person_mask(cid, image=img_l, layout=self.layout)
                                     if img_l else alpha_old)
                    except Exception:     # noqa: BLE001
                        pass
                if alpha_new is None:
                    try:
                        img_l = self.images.get('_l')
                        alpha_new = (preview.person_mask(cid, image=img_l, layout=self.layout)
                                     if img_l else alpha_old)
                    except Exception:     # noqa: BLE001
                        alpha_new = alpha_old
                over = []
                if glow:
                    ov_layer = anim_preview.overlay_layer(cid)
                    if ov_layer and ov_layer != layer:
                        try:
                            over, _ = anim_preview.frames(ov_layer)
                        except Exception:  # noqa: BLE001
                            over = []
                new_frames = movie_frames if movie else frames
                before_frames = frames          # 原版永远播「这张卡原来的层」
                self._anim_pending = (key, (new_frames, alpha_old, alpha_new, over, before_frames),
                                      cached and movie_cached)
            except Exception as exc:      # noqa: BLE001
                self._anim_pending = (key, exc, False)

        # 用户插队：优先级 0，排在所有静态预览之前（帧解码 0.2 s / 首次导出 2~4 s）
        self._runner.submit(0, work)

    def _consume_anim(self):
        pending = self._anim_pending
        if not pending:
            return
        self._anim_pending = None
        self._anim_loading = False
        key, data, cached = pending
        if key != self._anim_key:
            return
        if isinstance(data, Exception):
            self._status('动态背景失败：%s' % data)
            self.anim_on.set(False)
            self._stop_anim()
            preview.SKIP_STATIC_BG = False
            self._request()
            return
        self._anim_raw = data[0]
        self._person_alpha = data[1]
        self._person_alpha_new = data[2]
        self._anim_over = data[3]
        self._anim_raw_before = data[4] if len(data) > 4 else data[0]
        self._anim_idx = 0
        movie = getattr(self, 'movie_usm', None)
        self._status('动态预览：%s%s · %s · 新版%d帧%s（%s）'
                     % (os.path.basename(movie) if movie else key[1],
                        ('  +流光%d帧' % len(self._anim_over)) if self._anim_over else '',
                        self.anim_mode.get(), len(self._anim_raw),
                        '' if movie else '',
                        '缓存' if cached else '新解码'))
        self._tick()

    def _tick(self):
        if self._anim_job:
            self.root.after_cancel(self._anim_job)
            self._anim_job = None
        if (not self.anim_on.get() or not self._anim_raw or self._after_img is None
                or self._static_cid != self.current):
            return
        i = self._anim_idx
        self._anim_idx += 1
        frames_new = self._anim_raw
        # 原版只播这张卡原来的层；没有原层就保持静态，
        # 绝不能拿选中的替换影片去补 before（否则两栏永远是同一段）。
        frames_old = self._anim_raw_before or []
        frame = frames_new[i % len(frames_new)]
        old = frames_old[i % len(frames_old)] if frames_old else None
        movie = getattr(self, 'movie_usm', None)
        try:
            mode = self.anim_mode.get()
            before_img = None
            if mode.startswith('背景') or movie:
                # 底座用「只有底纹+人物」的那张，动效叠在人物之后、卡框之前，
                # 再把卡框/OVR/名字/星级重画到最上层（≈10 ms/帧）
                from cardrender import render
                # 新版用自己的遮罩（换过的 _l）；原版用原 _l 的遮罩。
                # 以前两栏共用原版遮罩，换图后会按旧轮廓合成 → 旧人物留下影子（T12）。
                alpha_new = self._person_alpha_new if self._person_alpha_new is not None \
                    else self._person_alpha
                if self._under_img is not None:
                    img = anim_preview.composite_behind(self._under_img, frame, alpha_new)
                    # 本工坊卡：f04 在动效/人物之上、官方卡框文字之下
                    if redraw_shop.card_kind(self.current) == 'tool':
                        f04 = self.images.get('f04')
                        if f04:
                            try:
                                key = (str(f04), os.path.getmtime(str(f04)))
                                if getattr(self, '_tool_f04_key', None) != key:
                                    im = Image.open(str(f04)).convert('RGBA')
                                    if im.size != (240, 340):
                                        im = im.resize((240, 340), Image.LANCZOS)
                                    self._tool_f04 = im
                                    self._tool_f04_key = key
                                img = img.copy()
                                img.alpha_composite(self._tool_f04)
                            except Exception:         # noqa: BLE001
                                pass
                    img = render.render(img, self.current, (240, 340), date=False)
                else:
                    img = anim_preview.composite_behind(self._after_img, frame, alpha_new)
                # 原版用**原来那层**的帧；没有原层就保持静态原版
                if self._before_under is not None and frames_old:
                    before_img = anim_preview.composite_behind(
                        self._before_under, old, self._person_alpha)
                    before_img = render.render(before_img, self.current, (240, 340), date=False)
                elif self._before_img is not None:
                    if frames_old:
                        before_img = anim_preview.composite_behind(
                            self._before_img, old, self._person_alpha)
                    else:
                        before_img = self._before_img
            else:
                img = anim_preview.composite(self._after_img, frame, mode)
                if self._before_img is not None:
                    before_img = (anim_preview.composite(self._before_img, old, mode)
                                  if frames_old else self._before_img)
            if self._anim_over and frames_old:
                ov = self._anim_over[i % len(self._anim_over)]
                img = anim_preview.composite(img, ov, anim_preview.OVERLAY_BLEND)
                if before_img is not None:
                    before_img = anim_preview.composite(
                        before_img, ov, anim_preview.OVERLAY_BLEND)
            # 原版/新版两栏都动；对比图和顶部标签保留。
            if (self._pair is not None and self._pair.width > 240
                    and self._pair.height > 340):
                pair = self._pair.copy()
                top = pair.height - 340
                if before_img is not None:
                    pair.alpha_composite(before_img.convert('RGBA'), (0, top))
                pair.alpha_composite(img.convert('RGBA'), (pair.width - 240, top))
                self._show(pair)
            else:
                self._show(img)
        except Exception as exc:          # noqa: BLE001
            self._log_error(exc)
            self._status('动态预览出错：%s（详见 error.log）' % exc)
            self.anim_on.set(False)
            self._stop_anim()
            preview.SKIP_STATIC_BG = False
            self._request()
            return
        self._anim_job = self.root.after(int(1000 / anim_preview.FPS), self._tick)

    def _stop_anim(self):
        if self._anim_job:
            self.root.after_cancel(self._anim_job)
            self._anim_job = None
        self._anim_raw = []
        self._anim_raw_before = []
        self._anim_idx = 0
        self._anim_loading = False
        if self._pair is not None:
            self._show(self._pair)
