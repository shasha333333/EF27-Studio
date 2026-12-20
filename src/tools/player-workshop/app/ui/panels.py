# -*- coding: utf-8 -*-
"""卡面重绘 · 选卡区、搜索/卡种/位置筛选、状态栏（PanelsMixin）"""
from core import common as redraw_common   # noqa: F401  先设 sys.path / ROOT
from core.common import (  # noqa: F401
    ACCENT,
    ANIM_MODE_DEFAULT,
    BG,
    FG,
    HERE,
    LOGS,
    MONTHS,
    MUTED,
    OK,
    OPT_DEFAULT,
    OPT_DEFAULTS,
    PANEL,
    PANEL2,
    SEARCH_HINT,
    SCOPES,
    TYPE_ORDER,
    VERSION,
    WARN,
)

import tkinter as tk  # noqa: E402
from tkinter import filedialog, messagebox, ttk  # noqa: E402

from cardrender import anim_preview  # noqa: E402
from cardrender import layers  # noqa: E402
from cardrender import preview  # noqa: E402
from cardrender import render  # noqa: E402
from PIL import Image, ImageTk  # noqa: E402

from core import pack as builder  # noqa: E402
from core import updates as update_paks  # noqa: E402
from core.cards import (REPLACE_BLOCKED, REPLACE_CHOICES, REPLACE_NO_INDEX,
                          REPLACE_OK)  # noqa: E402,F401


class PanelsMixin:
    # ------------------------------------------------------------ UI
    def _build_ui(self, parent=None):
        """界面统一在 `ui_layout.py`（**唯一创建控件的地方**）；这里只转调，逻辑不动。

        `parent` 传 Frame 时整套界面嵌进那个容器（球员工坊的「卡面」页）。
        """
        from ui import layout as ui_layout
        ui_layout.build_ui(self, parent)
    def _search_focus_in(self, _event):
        if self.search.get() == SEARCH_HINT:
            self.search.delete(0, 'end')
        self.search.configure(fg=FG)

    def _search_focus_out(self, _event):
        if not self.search.get().strip():
            self.search.delete(0, 'end')
            self.search.insert(0, SEARCH_HINT)
            self.search.configure(fg=MUTED)

    def _search_text(self):
        text = self.search.get().strip()
        return '' if text == SEARCH_HINT else text

    # ------------------------------------------------ 搜索快捷键 / 右键菜单（2026-11-30）
    def _focus_search(self, _event=None):
        """Ctrl+F：光标跳进搜索框并全选。"""
        try:
            self.search.focus_set()
            self.search.select_range(0, 'end')
        except Exception:                 # noqa: BLE001
            pass
        return 'break'

    def _clear_search(self):
        """搜索框右侧 ×：清空并刷新列表。"""
        try:
            self.search.delete(0, 'end')
            self.search.configure(fg=MUTED)
        except Exception:                 # noqa: BLE001
            pass
        self._fill_tree('')

    def _tree_menu_popup(self, event):
        """卡表右键：选中该行并弹出「复制卡号 / 复制名字」。"""
        iid = self.tree.identify_row(event.y)
        if not iid:
            return
        self.tree.selection_set(iid)
        if iid != self.current:
            self._on_select()
        menu = getattr(self, 'tree_menu', None)
        if menu is not None:
            try:
                menu.tk_popup(event.x_root, event.y_root)
            finally:
                menu.grab_release()

    def _copy_card_id(self):
        cid = self.current or (self.tree.selection() or ('',))[0]
        if not cid:
            return
        try:
            self.root.clipboard_clear()
            self.root.clipboard_append(cid)
            self._status('已复制卡号 %s' % cid)
        except Exception as exc:          # noqa: BLE001
            self._status('复制失败：%s' % exc)

    def _copy_card_name(self):
        cid = self.current or (self.tree.selection() or ('',))[0]
        if not cid:
            return
        name = self._name_of(cid)
        try:
            self.root.clipboard_clear()
            self.root.clipboard_append(name)
            self._status('已复制名字 %s' % name)
        except Exception as exc:          # noqa: BLE001
            self._status('复制失败：%s' % exc)

    def _set_scope(self, name):
        """切「全部 / 官方卡 / 自制卡」（自制卡暂时灰显）。"""
        if name not in SCOPES and name != '全部':
            return
        if name == SCOPES[1]:
            from core import common as redraw_common
            if not getattr(redraw_common, 'CUSTOM_SCOPE_ENABLED', False):
                self._status('自制卡暂时灰显（TODO.md 三件待办清完再放开）')
                return
        self.scope_var.set(name)
        self._paint_scope()
        self._fill_tree(self._search_text())

    def _paint_scope(self):
        cur = self.scope_var.get()
        if getattr(self, 'btn_all', None) is not None:
            self.btn_all.configure(style='Accent.TButton' if cur == '全部' else 'TButton')
        if getattr(self, 'btn_official', None) is not None:
            self.btn_official.configure(style='Accent.TButton' if cur == SCOPES[0] else 'TButton')
        if getattr(self, 'btn_custom', None) is not None:
            self.btn_custom.configure(style='Accent.TButton' if cur == SCOPES[1] else 'TButton')

    def _refresh_filter_values(self):
        """卡种 / 位置下拉的候选：**只列当前存档里真有的值**（卡种按 TYPE_ORDER，位置按 POSITIONS 顺序）。"""
        types, poss = set(), set()
        for c in self.cards:
            if c.get('tlabel'):
                types.add(c['tlabel'])
            if c.get('position'):
                poss.add(c['position'])
        extra = sorted(t for t in types if t not in TYPE_ORDER)
        try:
            from cardrender import render as _render
            pos_order = {p: i for i, p in enumerate(_render.positions())}
        except Exception:                 # noqa: BLE001
            pos_order = {}
        tvals = ['全部'] + [t for t in TYPE_ORDER if t in types] + extra
        pvals = ['全部'] + sorted(poss, key=lambda p: pos_order.get(p, 999))
        self.type_box.configure(values=tvals)
        self.pos_box.configure(values=pvals)
        if self.type_var.get() not in tvals:
            self.type_var.set('全部')
        if self.pos_var.get() not in pvals:
            self.pos_var.set('全部')

    def _reset_filters(self):
        """「重置筛选」：清搜索 + 卡种/位置回「全部」，然后重排列表。"""
        self.search.delete(0, 'end')
        self.search.insert(0, SEARCH_HINT)
        self.search.configure(fg=MUTED)
        self.type_var.set('全部')
        self.pos_var.set('全部')
        if hasattr(self, 'rep_var'):
            self.rep_var.set('全部')
        if getattr(self, 'only_dirty', None) is not None:
            self.only_dirty.set(False)
        self._fill_tree('')

    # ------------------------------------------------ 已修改 / 未出包（2026-11-30）
    def _layout_changed(self, lay):
        """这份布局是否偏离默认（只看人物 `_l` / 小图 `_` 的 zoom/dx/dy）。"""
        dflt = self._layout_default()
        for name in ('_l', '_'):
            cur = (lay or {}).get(name) or {}
            ref = dflt.get(name) or {}
            for k in ('zoom', 'dx', 'dy'):
                try:
                    if abs(float(cur.get(k, ref.get(k, 0))) - float(ref.get(k, 0))) > 0.01:
                        return True
                except (TypeError, ValueError):
                    continue
        return False

    def _pending_changes(self, cid=None):
        """这张卡有没有「还没出包」的改动（换过图 / 填过日期 / 拖过布局）。"""
        cid = cid or self.current
        if not cid:
            return False
        if cid in getattr(self, 'dirty', ()):
            return True
        if self._layout_changed((self._layouts or {}).get(cid)):
            return True
        return False

    def _mark_dirty(self, cid=None):
        cid = cid or self.current
        if not cid:
            return
        self.dirty.add(cid)
        self._refresh_row(cid)
        self._refresh_count()
        if cid == self.current:
            try:
                self._refresh_head()
            except Exception:          # noqa: BLE001
                pass

    def _mark_clean(self, cid=None):
        cid = cid or self.current
        if not cid:
            return
        self.dirty.discard(cid)
        self._refresh_row(cid)
        self._refresh_count()
        if cid == self.current:
            try:
                self._refresh_head()
            except Exception:          # noqa: BLE001
                pass

    def _row_values(self, card):
        """卡表一行：OVR / 名字（`● ` = 有改动还没出包）/ 卡号。

        可替换状态在**第 0 列的圆点图标**（`_rep_icon`），不占文字列。
        """
        name = card['name']
        if card['id'] in getattr(self, 'dirty', ()):
            name = '● ' + name
        return (card['ovr'], name, card['id'])

    def _rep_icon(self, card):
        """这一行该显示的小圆点（绿/黄/灰）；图标由 `ui_layout._rep_icons()` 生成。"""
        icons = getattr(self, '_rep_icons', None) or {}
        return icons.get(card.get('replace') or REPLACE_OK)

    def _card_of(self, cid):
        for card in self.cards:
            if card['id'] == cid:
                return card
        return {}

    def _replace_hint(self, card):
        """悬停提示文案：这张卡为什么能/不能换卡面。"""
        state = card.get('replace') or REPLACE_OK
        if state == REPLACE_NO_INDEX:
            return ('无索引（灰）\n'
                    '这张卡不在 native-layers.json 里，查不到槽位和模板，\n'
                    '出包会直接失败。先重建索引（build_index.py）。')
        if state == REPLACE_BLOCKED:
            blocked = '、'.join(card.get('upd_blocked') or []) or '（未知层）'
            return ('不可替换（黄）\n'
                    '卡面在更新包 %s 里，被挡住的层：%s\n'
                    '~mods 压不过更新包，出包写进去也不会生效。'
                    % (card.get('upd') or 'pc9xxx', blocked))
        return ('可替换（绿）\n'
                '卡面资源在基础包 / 工坊包，出包写进 ~mods 后游戏会读新图。')

    def _refresh_row(self, cid):
        """只更新这一行（不重建整张表，免得把选中丢掉）。"""
        if not cid or not hasattr(self, 'tree') or not self.tree.exists(cid):
            return
        for card in self.cards:
            if card['id'] == cid:
                try:
                    self.tree.item(cid, values=self._row_values(card),
                                   image=self._rep_icon(card))
                except Exception:          # noqa: BLE001
                    pass
                break

    def _has_live_changes(self):
        """当前卡**此刻**有没有静态改动（换图 / 日期框有内容 / 布局偏离默认）。

        `dirty` 只在动作发生时标；拖动布局不会即时标脏，所以筛「只看已修改」前要按现状补一次。
        """
        if self.images:
            return True
        try:
            if (self.date_day.get().strip() or self.date_month.get().strip()
                    or self.date_year.get().strip()):
                return True
        except Exception:                 # noqa: BLE001
            pass
        return self._layout_touched('_l') or self._layout_touched('_')

    def _fill_tree(self, keyword):
        tip = getattr(self, '_rep_tip', None)
        if tip is not None:
            tip.hide()                       # 表重建，悬停提示跟着收
        if self.current and self._has_live_changes():
            self.dirty.add(self.current)     # 拖动过布局也算法改动
        self.tree.delete(*self.tree.get_children())
        kw = keyword.lower()
        mode = self.sort_var.get()
        if mode.startswith('入库'):
            # 入库顺序：按 gameplayers.serial（原生签人递增发号），同号用 acquired_at 兜底
            cards = sorted(self.cards, key=lambda c: (c.get('serial', 10 ** 9), c.get('acq', '')),
                           reverse=('晚→早' in mode))
        else:
            cards = sorted(self.cards,
                           key=lambda c: (-(int(c['ovr']) if str(c['ovr']).isdigit() else 0),
                                          c['name']))
        n = 0
        hidden = 0
        scope = self.scope_var.get() if hasattr(self, 'scope_var') else SCOPES[0]
        tsel = self.type_var.get() if hasattr(self, 'type_var') else '全部'
        psel = self.pos_var.get() if hasattr(self, 'pos_var') else '全部'
        rsel = self.rep_var.get() if hasattr(self, 'rep_var') else '全部'
        only_dirty = bool(getattr(self, 'only_dirty', None) and self.only_dirty.get())
        kws = [w for w in kw.split() if w]     # 多关键字 = 全部命中（和加卡器一致）
        for c in cards:
            if scope != '全部':
                if scope == SCOPES[0] and not c.get('tool_card'):
                    hidden += 1
                    continue
                if scope == SCOPES[1] and not c.get('custom'):
                    hidden += 1
                    continue
            if tsel != '全部' and c.get('tlabel') != tsel:
                continue
            if psel != '全部' and c.get('position') != psel:
                continue
            if rsel != '全部' and (c.get('replace') or REPLACE_OK) != rsel:
                continue
            if only_dirty and c['id'] not in getattr(self, 'dirty', ()):
                continue
            if kws:
                # 搜索口径照加卡器：名字 / 卡号 / 设计码 / 卡种名（位置有独立筛选，不塞进来）
                hay = ' '.join((str(c.get('name') or '').lower(), c['id'],
                                str(c.get('design') or '').lower(),
                                str(c.get('tlabel') or '').lower(),
                                str(c.get('type') or '').lower()))
                if not all(w in hay for w in kws):
                    continue
            self.tree.insert('', 'end', iid=c['id'], values=self._row_values(c),
                             image=self._rep_icon(c))
            n += 1
        text = '%d 张（存档内共 %d 张有卡面资源' % (n, len(self.cards))
        if hidden:
            text += '，%d 张在当前范围外' % hidden
        bits = []
        if tsel != '全部':
            bits.append('卡种=%s' % tsel)
        if psel != '全部':
            bits.append('位置=%s' % psel)
        if rsel != '全部':
            bits.append('可替换=%s' % rsel)
        if only_dirty:
            bits.append('只看已修改')
        if kw.strip():
            bits.append('搜索「%s」' % kw.strip())
        self._count_head = text
        self._count_tail = ('｜筛选：' + ' '.join(bits)) if bits else ''
        self._refresh_count()

    def _refresh_count(self):
        """计数行 + 标题栏的「N 张未出包」（不重建卡表，只改文字）。"""
        dirty = getattr(self, 'dirty', None) or ()
        head = getattr(self, '_count_head', '')
        tail = getattr(self, '_count_tail', '')
        if not head:
            return
        extra = '，%d 张未出包' % len(dirty) if dirty else ''
        try:
            self.count.configure(text=head + extra + '）' + tail)
        except Exception:                 # noqa: BLE001
            pass
        try:
            self._library_count_var.set('%d 张卡' % len(self.tree.get_children()))
        except Exception:                 # noqa: BLE001
            pass
        try:
            self._update_title(dirty)
        except Exception:                 # noqa: BLE001
            pass

    def _update_title(self, dirty):
        """窗口标题（球员工坊重写这个，别写死成卡面重绘）。"""
        self.root.title('ef27 卡面重绘 v%s%s'
                        % (VERSION, ('　● %d 张未出包' % len(dirty)) if dirty else ''))

    # ------------------------------------------------------------ 按卡种套默认选项（记忆已关闭）
    def _apply_type_options(self, ctype):
        """切到某卡种：套用它的**默认**选项（不读 settings.json，也不写）。

        同一卡种内连续切卡不重置，避免刚勾的选项被下一张同种卡顶掉；
        换到别的卡种再切回来，会重新套默认值——这就是「记忆关闭」。
        """
        if ctype == self._opt_type:
            preview.HALF_BG = bool(self.half_bg.get())
            return
        cfg = dict(OPT_DEFAULT)
        cfg.update(OPT_DEFAULTS.get(ctype, {}))
        # 「开动效时关静态底」按卡种手填：skip-static-bg.json（改文件即生效，见 preview.skip_static_for）
        cfg['hide_bg'] = preview.skip_static_for(ctype, cfg['hide_bg'])
        self.half_bg.set(bool(cfg['half_bg']))
        self.anim_on.set(bool(cfg['anim_on']))
        self.anim_glow.set(bool(cfg['anim_glow']))
        self.hide_bg.set(bool(cfg['hide_bg']))
        self.anim_mode.set(ANIM_MODE_DEFAULT)
        self._opt_type = ctype
        preview.HALF_BG = bool(self.half_bg.get())

    # ------------------------------------------------------------ 选择 / 槽位
    def _on_select(self):
        sel = self.tree.selection()
        if not sel:
            return
        cid = sel[0]
        if cid == self.current:
            return
        prev = self.current
        if prev:                          # 上一张卡还有没出包的改动 → 标脏 + 状态栏提醒
            self._layouts[prev] = self.layout
            if self._pending_changes(prev):
                self.dirty.add(prev)
                self._refresh_row(prev)
                self._status('⚠ %s 有改动还没出包（卡表里带 ●，勾「只看已修改」可找回）'
                             % self._name_of(prev))
        if self.current:                 # 先把上一张卡的缩放/位移存回去（切回来还在）
            self._layouts[self.current] = self.layout
        self.current = cid
        self.images = {}
        self._person_alpha = None       # 遮罩跟着卡走，别把上一张的人物轮廓带过来
        self._person_alpha_new = None
        self._drag = None
        self._land_drag = None          # 切卡别把上一张的拖动起点带过来
        for attr in ('_canvas_job', '_big_job'):
            job = getattr(self, attr, None)
            if job:
                try:
                    self.root.after_cancel(job)
                except Exception:         # noqa: BLE001
                    pass
                setattr(self, attr, None)
        lay = self._layouts.get(cid)
        if lay is None:                  # 新卡：从默认布局开始，别继承上一张卡的缩放
            lay = self._layout_default()
            self._layouts[cid] = lay
        self.layout = lay
        # 卡种决定默认行为（2026-11-28 用户，配置记忆已关闭）：
        #   普卡(Standard) = 没有真正的动效层 → 动态背景**默认关**（勾选框直接置灰）
        #   POTD / ShowTime / Epic = 默认全开（含「开动效时关静态背景」）
        #   其余卡种 = 除「开动效时关静态背景」外全开（保留静态底）
        #   POTD(0x33) 在 _request() 里还有一道强制关静态底
        try:
            from cardrender import render
            self._ctype = render.card_type(cid)
        except Exception:                 # noqa: BLE001
            self._ctype = ''
        # 切到新卡种就套默认值；同卡种内连续切卡保留当前勾选
        self._apply_type_options(self._ctype)
        is_standard = self._ctype == 'Standard'
        try:
            self.anim_chk.state(['disabled'] if is_standard else ['!disabled'])
        except Exception:                 # noqa: BLE001
            pass
        if is_standard and self.anim_on.get():
            self.anim_on.set(False)
            self._anim_want = False
            self._stop_anim()
        self._refresh_head()
        # 官方卡 / 自制卡的槽位行不同：切到另一类时重建一次（2026-12-11）
        try:
            from core import shop as redraw_shop
            kind = 'custom' if redraw_shop.is_custom(cid) else 'official'
        except Exception:             # noqa: BLE001
            kind = 'official'
        if kind != getattr(self, '_slot_kind', None):
            self._slot_kind = kind
            self._build_slot_rows()
        self._refresh_slots()
        self._movie_refresh()           # 动效影片块跟着当前卡走（自带后台算影响张数）
        self._refresh_date_controls()   # 索引缺卡 / 没有 f09 → 日期输入直接置灰
        self._stop_anim()
        self._anim_raw = []
        self._anim_key = None
        self._anim_want = False
        self._anim_names_cid = None     # 新卡的层名还没枚举好
        self.anim_layer.set('')         # 换卡先清空，层名好了按本卡默认（含 overrides）重选
        # 动效层名枚举（要读 anim-map.csv / 扫 usm 名表，首次可能几百毫秒）
        # 丢到**最低优先级**后台：静态预览先出，名字好了再补下拉（_poll 里应用）
        job = self._jobs + 1

        def work_names():
            try:
                names = list(anim_preview.layers_for(cid))
            except Exception:                 # noqa: BLE001
                names = []
            try:
                bg = anim_preview.background_layer(cid)
            except Exception:                 # noqa: BLE001
                bg = None
            try:
                ov = anim_preview.overlay_layer(cid)
            except Exception:                 # noqa: BLE001
                ov = None
            if bg and bg not in names:
                names.insert(0, bg)
            if ov and ov not in names:
                names.insert(1 if bg else 0, ov)
            self._anim_names_pending = (job, cid, names, bg, ov)

        self._runner.submit(2, work_names)
        self._request()

    def _name_of(self, cid):
        for c in self.cards:
            if c['id'] == cid:
                return c['name']
        return '?'

    def _ovr_of(self, cid):
        for c in self.cards:
            if c['id'] == cid:
                return c['ovr']
        return ''

    def _design_label(self, cid, card=None):
        """顶部「设计码」显示：索引只记「有每卡设计层」的 2,101 张，其余用卡号位段兜底。

        `native-layers.json` 的 `design` 来自 `<设计>_<层>_<卡号>_` 文件名，只有 0300/0301/0501
        这些**每卡**有设计层的设计才有；Epic/ShowTime/Highlight 等的设计层是 agent 级共享
        （`0500_<agent>_f04`），索引里 design 为 null。设计码本身由卡号 bits 40–47 决定
        （`layers.design_of()`，1124 个样本 0 例外），所以这里兜底显示，并标注「仅ID」。
        """
        d = (card or {}).get('design')
        if d:
            return d
        guess = layers.design_of(cid)
        if guess == '0000':
            return '无（普卡）'
        return '%s·仅ID' % guess

    def _update_hit(self):
        """当前卡的原生卡面在哪个更新包里（None = 基础包，可以正常出包）。

        `~mods` 压不过 `ProgramData\\...\\Download\\pc9xxx`：命中就禁用替换/出包，
        并在顶部与卡名上加 ⚠ 标记（实测见 `update_paks.py` 顶部注释）。
        """
        cid = self.current
        if not cid:
            self._upd, self._upd_cid = None, None
            return None
        try:
            from core import shop as redraw_shop
            if redraw_shop.is_custom(cid):
                self._upd, self._upd_cid = None, None
                return None       # 自制卡不在任何更新包里，跳过扫描
        except Exception:                 # noqa: BLE001
            pass
        if self._upd_cid != cid:
            self._upd = update_paks.hit_of(cid)
            self._upd_cid = cid
        return self._upd

    def _refresh_head(self):
        """刷新顶部卡信息（名字/OVR/设计码 + 是否已装包）。还原后可单独重调。"""
        cid = self.current
        if not cid:
            return
        try:
            card = layers.card(cid)
        except Exception:                 # noqa: BLE001  索引里没有（有卡无图）
            card = {}
        mark = '' if not builder.installed_files(cid) else '  ·  ✅ 已装包'
        if cid in getattr(self, 'dirty', ()):
            mark += '  ·  ● 有改动未出包'
        hit = self._update_hit()
        if hit:
            mark += '  ·  ⚠ 卡面在更新包 %s（出包不生效）' % hit
        try:
            self.build_btn.state(['disabled'] if hit else ['!disabled'])
        except Exception:                 # noqa: BLE001
            pass
        self.head.configure(text='%s  ·  OVR %s  ·  %s  ·  设计码 %s%s'
                                   % (self._name_of(cid), self._ovr_of(cid), cid,
                                      self._design_label(cid, card), mark))

    def _status(self, text):
        self.status.configure(text=text)

    def _log_error(self, exc):
        """把预览异常连同卡号/卡种写进 error.log（GUI 只看状态栏看不出堆栈）。"""
        import datetime
        import traceback
        try:
            LOGS.mkdir(parents=True, exist_ok=True)
            with (LOGS / 'error.log').open('a', encoding='utf-8') as f:
                f.write('\n[%s] card=%s type=%s\n'
                        % (datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                           self.current, self._ctype))
                f.write(''.join(traceback.format_exception(type(exc), exc,
                                                           exc.__traceback__)))
        except OSError:
            pass
