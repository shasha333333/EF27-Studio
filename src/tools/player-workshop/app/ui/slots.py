# -*- coding: utf-8 -*-
"""卡面重绘 · 槽位选图、日期角标、布局默认值/复位（SlotsMixin）"""
import json
from pathlib import Path

from core import common as redraw_common   # noqa: F401  先设 sys.path / ROOT
from core.common import (  # noqa: F401
    ACCENT,
    FG,
    MONTHS,
    MUTED,
    OK,
    PANEL,
    PANEL2,
    resource_dir,
    WARN,
)

import tkinter as tk  # noqa: E402
from tkinter import filedialog, messagebox, ttk  # noqa: E402

from cardrender import anim_preview  # noqa: E402
from cardrender import layers  # noqa: E402
from cardrender import preview  # noqa: E402
from cardrender import render  # noqa: E402
from core.cards import (REPLACE_BLOCKED, REPLACE_NO_INDEX,  # noqa: E402
                          REPLACE_OK)
from PIL import Image, ImageTk  # noqa: E402


class SlotsMixin:
    def _load_cardface_presets(self):
        try:
            data = json.loads((redraw_common.APP / 'data' / 'cardface-presets.json')
                              .read_text(encoding='utf-8'))
        except (OSError, ValueError):
            return []
        presets = data.get('presets') if isinstance(data, dict) else None
        return [p for p in (presets or []) if isinstance(p, dict)]

    def _find_preset_usm(self, name):
        name = Path(str(name)).name
        roots = (redraw_common.STUDIO / 'src' / 'tools' / 'card-redraw' / '_data' / 'cache' / 'anim',
                 redraw_common.PROJ / 'cache' / 'anim')
        for base in roots:
            if not base.is_dir():
                continue
            for p in base.rglob(name):
                return str(p)
        return None

    def _apply_cardface_preset(self, preset):
        if not self.current:
            self._status('先选一张卡再套组合')
            return
        root = preset.get('root') or 'app/data/resources/design_epic_bigtime_showtime_dist'
        rp = Path(root)
        if not rp.is_absolute():
            rp = redraw_common.PROJ / rp
        applied = []
        for key in ('f01', 'f04', 'm06', 'm01'):
            value = preset.get(key)
            if not value:
                continue
            p = Path(value)
            if not p.is_absolute():
                p = rp / p
            if p.is_file():
                self.images[key] = str(p)
                applied.append(key)
        f02 = preset.get('f02')
        if f02:
            layer = Path(str(f02)).name
            if layer.lower().endswith('.usm'):
                layer = layer[:-4]
            if layer.endswith('_v'):
                layer = layer[:-2]
            self.movie_layer = layer
            usm = self._find_preset_usm(f02)
            self.movie_usm = usm or str(f02)
            self.movie_dirty = True
            if usm and hasattr(self, '_movie_preview'):
                try:
                    self._movie_preview()
                except Exception:             # noqa: BLE001
                    pass
        self._mark_dirty()
        self._refresh_slots()
        self._request()
        self._status('已套用组合 %s：%s%s'
                     % (preset.get('name') or '?', '/'.join(applied),
                        ' + f02' if f02 else ''))

    def _pick_cardface_preset(self):
        presets = self._load_cardface_presets()
        if not presets:
            self._info('一键配置', '没有找到 app\\data\\cardface-presets.json')
            return
        if len(presets) == 1:
            self._apply_cardface_preset(presets[0])
            return
        menu = tk.Menu(self.root, tearoff=0)
        for p in presets:
            menu.add_command(label=p.get('name') or '未命名',
                             command=lambda p=p: self._apply_cardface_preset(p))
        try:
            menu.tk_popup(self.root.winfo_pointerx(), self.root.winfo_pointery())
        finally:
            menu.grab_release()

    def _add_slot_row(self, parent, name, text, row):
        """界面在 `ui_layout.add_slot_row()`。"""
        from ui import layout as ui_layout
        ui_layout.add_slot_row(self, parent, name, text, row)
    def _build_slot_rows(self):
        """界面在 `ui_layout.build_slot_rows()`。"""
        from ui import layout as ui_layout
        ui_layout.build_slot_rows(self)
    def _toggle_f09(self):
        """展开/收起「角标 f09 直接替换图片」这一排。"""
        self._f09_open = not self._f09_open
        if self._f09_open:
            self.f09_frame.grid(row=3, column=0, sticky='w', pady=(2, 0))
            self.f09_toggle.configure(text='▾ 角标 f09（直接替换图片）')
        else:
            self.f09_frame.grid_remove()
            self.f09_toggle.configure(text='▸ 角标 f09（直接替换图片）')

    def _slot_map(self, cid=None):
        """当前卡的槽位表 `{名字: slot}`；这张卡不在容器索引里（有卡无图）时返回 `{}`。

        `layers.slots()` 对索引缺卡是抛 `UnknownCard` 的；GUI 里「索引缺卡也入列」，
        所以这里统一吞掉，调用方按「没有可换的层」处理（2026-11-29：以前选中这种卡会直接抛）。
        """
        cid = cid or self.current
        if not cid:
            return {}
        try:
            from core import shop as redraw_shop
            if getattr(self, '_draft', None) and hasattr(self, '_draft_id') \
                    and str(cid) == str(self._draft_id()):
                return redraw_shop.tool_slot_map(cid)
            if redraw_shop.card_kind(cid) == 'tool':
                return redraw_shop.tool_slot_map(cid)
            if redraw_shop.is_custom(cid):
                return redraw_shop.slot_map(cid)
        except Exception:             # noqa: BLE001
            pass
        try:
            return {s['name']: s for s in layers.slots(cid)}
        except Exception:                 # noqa: BLE001  UnknownCard / 索引文件缺失
            try:
                from core import shop as redraw_shop
                if redraw_shop.is_custom(cid):
                    return redraw_shop.slot_map(cid)
            except Exception:             # noqa: BLE001
                pass
            return {}

    # 槽位状态的图标/短文字（和卡表同一套彩色圆点：绿=可替换、黄=不可替换、灰=无索引）
    _SLOT_LABEL = {'_': '小图 _', '_l': '立绘 _l', 'f01': '底纹 f01', 'f09': '角标 f09',
                   'f04': '大图框 f04', 'm06': '横版框 m06', 'm01': '横版底 m01',
                   'f': '整卡面 f'}

    def _slot_state(self, slot, hit):
        """返回 (状态键, 短文字, 颜色)。"""
        if hit:
            return REPLACE_BLOCKED, '不可替换', WARN
        if slot is None:
            return REPLACE_NO_INDEX, '无索引', MUTED
        if slot.get('editable'):
            return REPLACE_OK, '可替换', OK
        return REPLACE_BLOCKED, '不可替换', WARN

    def _slot_hint(self, name):
        """槽位文字上的悬停说明：为什么能/不能换这一层。"""
        by_name = self._slot_map()
        slot = by_name.get(name)
        hit = self._update_hit() if hasattr(self, '_update_hit') else None
        label = self._SLOT_LABEL.get(name, name)
        if hit:
            return ('不可替换（黄）\n%s：这张卡的卡面在更新包 %s 里。\n'
                    '~mods 压不过更新包，选图不会生效；右边「导出」仍可导原版图。' % (label, hit))
        if slot is None:
            return ('无索引（灰）\n%s：这张卡不在 native-layers.json 里，查不到这一层的槽位。\n'
                    '出包前先重建索引（work\\ef27-base\\card-render\\cardrender\\native-layers.json）。' % label)
        size = slot.get('size') or ()
        dims = ('%d×%d' % (size[0], size[1])) if len(size) >= 2 else '目标尺寸'
        if slot.get('editable'):
            text = ('可替换（绿）\n%s（%s）——出包会把改过的图写进 ~mods 容器。' % (label, dims))
        else:
            text = ('不可替换（黄）\n%s：%s' % (label, slot.get('reason') or '这一层不可换'))
        if name in self.images:
            text += '\n当前已选：%s' % self.images[name]
        return text

    def _refresh_slots(self):
        tip = getattr(self, '_slot_tip', None)
        if tip is not None:
            tip.hide()
        by_name = self._slot_map()
        hit = self._update_hit() if hasattr(self, '_update_hit') else None
        icons = getattr(self, '_rep_icons', None) or {}
        for name, row in self.rows.items():
            slot = by_name.get(name)
            exp = row.get('export')       # 导出按钮：能导原版/成品就留着
            state, short, color = self._slot_state(slot, hit)
            if hit:                       # 卡面在更新包里：压不过，换图不会生效
                row['pick'].state(['disabled'])
                row['clear'].state(['disabled'])
                if exp is not None:       # 但原版图还能导出来看
                    exp.state(['!disabled'])
                short = '更新包 %s' % hit
            elif slot is None:            # 索引缺卡：所有槽位都不可换
                row['pick'].state(['disabled'])
                row['clear'].state(['disabled'])
                if exp is not None:
                    exp.state(['disabled'])
            elif slot['editable']:
                row['pick'].state(['!disabled'])
                row['clear'].state(['!disabled'])
                if exp is not None:
                    exp.state(['!disabled'])
            else:
                row['pick'].state(['disabled'])
                row['clear'].state(['disabled'])
                if exp is not None:       # 没这层就导不出来
                    exp.state(['!disabled'] if slot.get('present') else ['disabled'])
            if name in self.images:
                short += ' · 已选图'
                color = ACCENT
            icon = icons.get(state)
            try:
                row['state'].configure(image=icon or '', text=short,
                                       compound='left' if icon else 'none',
                                       foreground=color)
            except Exception:             # noqa: BLE001
                row['state'].configure(text=short, foreground=color)

    def _refresh_date_controls(self):
        """日期角标输入：这张卡写不了 f09（或不在容器索引里）就**禁用**（2026-11-29 用户要求）。"""
        hit = self._update_hit() if hasattr(self, '_update_hit') else None
        if hit:                           # 更新包里的卡：出包不生效，日期也别让填
            for w in (self.date_day_entry, self.date_month_box, self.date_year_entry):
                try:
                    w.configure(state='disabled')
                except Exception:         # noqa: BLE001
                    pass
            self._date_hint.configure(
                text='日期角标已禁用：这张卡的卡面在更新包 %s 里（~mods 出包不生效）' % hit)
            for var in (self.date_day, self.date_month, self.date_year):
                try:
                    var.set('')
                except Exception:         # noqa: BLE001
                    pass
            try:
                from cardrender import render as _r
                _r.DATE_TEXT = ''
            except Exception:             # noqa: BLE001
                pass
            return
        slots = self._slot_map()
        state, why = 'ok', ''
        if not slots:
            state, why = 'noindex', '这张卡不在容器索引（native-layers.json）里，查不到 f09 层'
        elif not (slots.get('f09') or {}).get('editable'):
            state, why = 'nof09', '这张卡没有 f09 角标层'
        ok = state == 'ok'
        for w, on_state in ((self.date_day_entry, 'normal'), (self.date_month_box, 'readonly'),
                            (self.date_year_entry, 'normal')):
            try:
                w.configure(state=on_state if ok else 'disabled')
            except Exception:             # noqa: BLE001
                pass
        if ok:
            self._date_hint.configure(text='日期：日 / 月 / 年（日、年各限 2 位数字，如 11 Jan 15）')
            return
        self._date_hint.configure(text='日期角标已禁用：%s' % why)
        for var in (self.date_day, self.date_month, self.date_year):
            try:
                var.set('')               # 别留着一张卡的日期去套下一张
            except Exception:             # noqa: BLE001
                pass
        try:
            from cardrender import render as _r
            _r.DATE_TEXT = ''
        except Exception:                 # noqa: BLE001
            pass

    def _pick(self, name):
        if not self.current:
            return
        hit = self._update_hit() if hasattr(self, '_update_hit') else None
        if hit:
            self._status('这张卡的卡面在更新包 %s 里，~mods 覆盖不掉，换图不会生效' % hit)
            return
        by_name = self._slot_map()
        if not by_name.get(name):
            self._status('这张卡不在容器索引里（有卡无图），换不了层')
            return
        opts = dict(title='给 %s 选图' % name,
                    filetypes=[('图片', '*.png *.jpg *.jpeg *.webp'), ('全部', '*.*')])
        initial = resource_dir(name)
        if initial:
            opts['initialdir'] = initial
        path = filedialog.askopenfilename(**opts)
        if not path:
            return
        self.images[name] = path
        self._mark_dirty()
        size = by_name[name]['size']
        self._status('已换 %s（目标 %d×%d）' % (name, size[0], size[1]))
        self._refresh_slots()
        self._request()

    def _clear(self, name):
        self.images.pop(name, None)
        self._sync_dirty()
        self._refresh_slots()
        self._request()

    def _clear_images(self):
        self.images = {}
        self._sync_dirty()
        self._refresh_slots()
        self._request()

    def _export_slot(self, name):
        """导出这一层的**成品图**（= 出包时会写进容器的样子；没换图就导原版层）。

        `_` 会带上当前「小图背景」和拖拽布局，`_l` 带上人物缩放/位移，`f01` 按 cover 出 240×340。
        默认存到 `_data\\exports\\<卡号>_<层>.png`。
        """
        cid = self.current
        if not cid:
            self._status('先选一张卡再导出')
            return
        from cardrender import face                         # 与出包同一条 prepare 链路
        src = self.images.get(name)
        note = ''
        if not src:
            try:
                d = preview.fetch_orig(cid) or {}
            except Exception as exc:        # noqa: BLE001
                self._log_error(exc)
                d = {}
            src = d.get(name)
            if not src and name == 'f01':
                src = preview.design_layer(cid, 'f01')
            note = '（原版层）'
        if not src:
            self._status('这张卡没有 %s 层，导不出来' % name)
            return
        try:
            if name in ('m01', 'm06'):
                img = face.bg_canvas(src, (180, 120))
            else:
                img = face.prepare(name, src,
                                   self._small_fill() if name == '_' else None,
                                   (self.layout or {}).get(name))
        except Exception as exc:            # noqa: BLE001
            self._log_error(exc)
            self._status('导出失败：%s' % exc)
            return
        out_dir = redraw_common.DATA / 'exports'
        try:
            out_dir.mkdir(parents=True, exist_ok=True)
        except OSError:
            pass
        path = filedialog.asksaveasfilename(
            title='导出 %s' % name, defaultextension='.png',
            initialdir=str(out_dir),
            initialfile='%s_%s.png' % (cid, name),
            filetypes=[('PNG 图片', '*.png')])
        if not path:
            return
        try:
            img.save(path)
        except OSError as exc:
            self._status('保存失败：%s' % exc)
            return
        self._status('已导出 %s%s' % (path, note))

    def _sync_dirty(self):
        """按当前状态决定这张卡还算不算「有改动未出包」。"""
        changed = bool(self.images) or bool(getattr(render, 'DATE_TEXT', ''))
        if not changed:
            changed = self._layout_touched('_l') or self._layout_touched('_')
        if changed:
            self._mark_dirty()
        else:
            self._mark_clean()

    # ------------------------------------------------------------ 小图拖拽
    def _resolve_fill(self, cid, choice, images=None):
        """把下拉框选择解析成 fill；m01 缺失退 f01。可在后台线程调用。"""
        images = images or {}
        if not cid:
            return None
        if choice == 'f01 底纹':
            return images.get('f01') or preview.design_layer(cid, 'f01')
        if choice == 'm01 底纹':
            return preview.design_layer(cid, 'm01') or preview.design_layer(cid, 'f01')
        if choice.startswith('b02'):
            # 原生小图背景（240×340 的 b02，按固定窗口裁成 180×180）；
            # 没有 b02 的卡依次退 m01 → f01，别因为默认值变成 b02 就一张空底
            try:
                return (preview.small_bg_b02(cid)
                        or preview.design_layer(cid, 'm01')
                        or preview.design_layer(cid, 'f01'))
            except Exception:            # noqa: BLE001
                return None
        if choice == '深灰':
            return (16, 20, 24)
        if choice == '自选图片…':
            return getattr(self, '_custom_fill', None)
        return None

    def _small_fill(self):
        """主线程用：当前卡的 fill（design_layer 有内存缓存，首次可能导出几秒）。"""
        choice = self.fill_var.get() if hasattr(self, 'fill_var') else '透明'
        return self._resolve_fill(self.current, choice, self.images)

    def _on_fill_change(self):
        if self.fill_var.get() == '自选图片…':
            opts = dict(title='选小图背景',
                        filetypes=[('图片', '*.png *.jpg *.jpeg *.webp')])
            initial = resource_dir('b02')
            if initial:
                opts['initialdir'] = initial
            path = filedialog.askopenfilename(**opts)
            if not path:
                self.fill_var.set('透明')
            else:
                self._custom_fill = path
        self._refresh_small(0)        # 背景只影响小图，不用整卡重算（也免得闪"加载中"）

    def _on_half_bg(self):
        """「底纹只铺上半张」：没有每卡 f01 时，agent/设计级 m01 只铺上半、下缘羽化。"""
        preview.HALF_BG = bool(self.half_bg.get())
        self._request()

    @staticmethod
    def _only_two_digits(proposed):
        """Entry 的按键校验：只允许 0~2 位数字（日、年两个框，2026-11-29 用户要求）。"""
        return proposed == '' or (proposed.isdigit() and len(proposed) <= 2)

    def _date_value(self):
        """把 日/月/年 三个框拼成 `11 Jan '15`；空或非法返回 ''（不画）。

        日、年都**只接受最多 2 位数字**（输入框本身已挡；这里再兜一次，粘贴/旧值都拦）。
        日用真实月天数校验（31 Feb 这类判非法）。
        """
        day = self.date_day.get().strip()
        mon = self.date_month.get().strip()
        year = self.date_year.get().strip().lstrip("'")
        if not day and not year:
            return ''
        if not (day.isdigit() and 1 <= len(day) <= 2):
            return ''
        if not (year.isdigit() and len(year) <= 2):
            return ''
        if mon not in MONTHS:
            return ''
        year = year.zfill(2)              # "5" → "05"（游戏里 `%b '%y` 是两位年份）
        # 用真实月天数校验（31 Feb 这类直接判非法）
        import calendar
        last = calendar.monthrange(2000 + int(year), MONTHS.index(mon) + 1)[1]
        d = int(day)
        if not 1 <= d <= last:
            return ''
        return "%d %s '%s" % (d, mon, year)

    def _on_date_change(self):
        """日期角标：日/月/年三个框 → `render.DATE_TEXT`，非法就不改、只提示。"""
        from cardrender import render
        text = self._date_value()
        if (self.date_day.get().strip() or self.date_year.get().strip()) and not text:
            self._status('日期无效：按「日 / 月 / 年」填，日、年最多 2 位数字（如 11 Jan 15），'
                         '日不能超过当月天数')
            return
        if text == render.DATE_TEXT:
            return
        render.DATE_TEXT = text
        self._sync_dirty()                # 填/清日期也算改动（出包才会写进 f09）
        if text:
            self._status('日期角标：%s（写进 f09，出包时生效）' % text)
        if text and self._ctype == 'Standard':
            self._status('普卡（标准卡）没有日期角标层，日期只在有 f09 的卡上能显示')
        self._request()

    def _on_hide_bg_with_anim(self):
        """「开动态图时关掉静态背景」：重跑预览，_request() 里会同步 preview.SKIP_STATIC_BG。"""
        self._request()

    def _layout_default(self):
        """一张卡的小图布局默认值（缩放 1、无位移）。"""
        return {'_l': {'zoom': 1.0, 'dx': 0, 'dy': 0},
                '_': {'zoom': 1.0, 'dx': 0, 'dy': 0,
                      'fill_zoom': 1.0, 'fill_dx': 0, 'fill_dy': 0},
                # 横版人像**独立坐标**（默认与 `_` 同值；勾「联动」时两边一起改）
                'land': {'zoom': 1.0, 'dx': 0, 'dy': 0}}

    def _reset_layout(self):
        """「复位布局」：当前卡的小图人物/背景缩放位移全回默认。

        和「还原这张卡 / 一键还原」不是一回事——那两个删 `~mods` 里的包，这个只清预览布局。
        """
        if not self.current:
            return
        self.layout = self._layout_default()
        self._layouts[self.current] = self.layout
        self._sync_dirty()                # 回默认布局 = 这一项不再算改动
        self._refresh_small(0)
        self._big_seq += 1
        self._draw_big(0)
        self._request(soft=True)
        self._status('布局已复位（只清预览，不动已装的 mod 包）')

    def _layout_touched(self, name):
        """这一层的拖拽/缩放是否偏离默认（zoom 1 / dx 0 / dy 0，容差 0.01）。"""
        lay = (self.layout or {}).get(name) or {}
        dflt = (self._layout_default() or {}).get(name) or {}
        for k in ('zoom', 'dx', 'dy'):
            try:
                if abs(float(lay.get(k, dflt.get(k))) - float(dflt.get(k))) > 0.01:
                    return True
            except (TypeError, ValueError):
                return False
        return False
