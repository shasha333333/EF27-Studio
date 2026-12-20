# -*- coding: utf-8 -*-
"""草稿字段编辑器：数据页（36 项记录字段 / 适性 / 技能 / Com）+ 建模页（身体 / 外观 107）。

为什么新建：现有数据页只有「名字 + 短名 + 26 项属性」（main._build_data_tab 里的 Spinbox 网格），
没有记录字段/适性/技能编辑器。**26 项属性继续用原有网格**（这里不重复建），
本模块只补草稿需要的其余可写字段，并且只在草稿态显示（真卡保持原样）。

规则（2026-12-13 用户定）：
  · 每个字段都带来源徽标：人物卡 / 默认档 / 已改；
  · 一改动就写进同一个内存 Draft（lab.draft.set_value），不落盘；
  · 硬域（位宽 / lab 规则）越界标红，软域（官方样本）只提示；
  · 建模 11 项不在本模块（建模区域专用视图，读同一份 appearance.fields）；
  · 2026-12-13 用户要求：身体（身高/体重/年龄）与外观 107 字段从数据页移到建模页，
    见 `PhysicalEditor`；数据页不再重复这两块。
"""
import json
import os
import tkinter as tk
from tkinter import ttk

import draft as D
from core.common import FG, MUTED, OK, WARN

SOURCE_LABEL = {'person_card': '人物卡', 'special': '特殊卡', 'card': '真卡',
                'default': '默认档', 'user': '已改'}
SOURCE_COLOR = {'person_card': MUTED, 'special': WARN, 'card': MUTED,
                'default': WARN, 'user': OK}
POSITION_NAMES = [name for name, _code in sorted(D.fields.POSITION_CODES.items(),
                                                 key=lambda item: item[1])]
ENUMS_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                          'data', 'field-enums.json')
IDENTITY_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                             'data', 'identity-names.json')
_ENUMS = None
_IDENTITY = None


def _enums():
    global _ENUMS
    if _ENUMS is None:
        try:
            with open(ENUMS_FILE, encoding='utf-8') as fh:
                doc = json.load(fh)
            _ENUMS = doc.get('fields') or {}
        except (OSError, ValueError):
            _ENUMS = {}
    return _ENUMS


def identity_map(kind):
    """kind='nations'/'clubs' → {原 ID 字符串: 名称}。"""
    global _IDENTITY
    if _IDENTITY is None:
        try:
            with open(IDENTITY_FILE, encoding='utf-8') as fh:
                _IDENTITY = json.load(fh)
        except (OSError, ValueError):
            _IDENTITY = {}
    return _IDENTITY.get(kind) or {}


def enum_for(key):
    """字段 → {原码: 显示文字}；没有定义返回 None（保持数字输入）。"""
    return _enums().get(key)


def _badge(parent):
    return ttk.Label(parent, text='', foreground=MUTED, width=5,
                     anchor='e', style='Muted.TLabel')


class Collapsible(ttk.Frame):
    """带折叠头的分组；`open_=False` 默认收起（高级字段用）。"""

    def __init__(self, parent, title, open_=True):
        super().__init__(parent)
        self.open = tk.BooleanVar(value=bool(open_))
        self.head = ttk.Button(self, text=self._text(title), width=14,
                               command=self.toggle)
        self.head.pack(anchor='w')
        self.body = ttk.Frame(self)
        self.title = title
        if self.open.get():
            self.body.pack(fill='x', padx=(6, 0), pady=(2, 4))

    def _text(self, title):
        return ('▾ ' if self.open.get() else '▸ ') + title

    def toggle(self):
        self.open.set(not self.open.get())
        self.head.configure(text=self._text(self.title))
        if self.open.get():
            self.body.pack(fill='x', padx=(6, 0), pady=(2, 4))
        else:
            self.body.pack_forget()


class IntRow(ttk.Frame):
    """一个整数字段：标签 + 数字框 + 来源徽标 + 越域标记。"""

    def __init__(self, parent, label, key, value, lo, hi, on_change,
                 soft=None, width=6, row=0):
        super().__init__(parent)
        self.key = key
        self.lo, self.hi = int(lo), int(hi)
        self.soft = soft
        self.on_change = on_change
        self.var = tk.StringVar(value=str(int(value)))
        self.label = ttk.Label(self, text=label, width=11, anchor='w')
        self.label.grid(row=row, column=0, sticky='w')
        self.box = ttk.Spinbox(self, from_=self.lo, to=self.hi, width=width,
                               textvariable=self.var, justify='center')
        self.box.grid(row=row, column=1, sticky='w', padx=3)
        self.warn = ttk.Label(self, text='', width=1, foreground=WARN)
        self.warn.grid(row=row, column=2)
        self.badge = _badge(self)
        self.badge.grid(row=row, column=3, sticky='e', padx=(6, 0))
        self.var.trace_add('write', lambda *a: self._edited())
        self._paint_soft()

    def set(self, value, source):
        self.var.set(str(int(value)))
        self.set_source(source)
        self._paint_soft()

    def set_source(self, source):
        self.badge.configure(text=SOURCE_LABEL.get(source, source or ''),
                             foreground=SOURCE_COLOR.get(source, MUTED))

    def _value(self):
        try:
            return int(self.var.get())
        except (TypeError, ValueError):
            return None

    def _edited(self):
        value = self._value()
        if value is None:
            self.label.configure(foreground=WARN)
            return
        ok = self.lo <= value <= self.hi
        self.label.configure(foreground=FG if ok else '#ff6b6b')
        self._paint_soft()
        if ok:
            self.on_change(self.key, value)
            self.set_source('user')

    def _paint_soft(self):
        value = self._value()
        if value is None or not self.soft:
            self.warn.configure(text='')
            return
        lo, hi = self.soft
        self.warn.configure(text='!' if not lo <= value <= hi else '')

    def mark_error(self, text):
        self.label.configure(foreground='#ff6b6b')
        self.warn.configure(text='!')


class ChoiceRow(ttk.Frame):
    """枚举字段（主位置）：显示名字，写数字码。"""

    def __init__(self, parent, label, key, value, names, codes, on_change, row=0):
        super().__init__(parent)
        self.key = key
        self.on_change = on_change
        self.codes = codes
        self.var = tk.StringVar()
        ttk.Label(self, text=label, width=11, anchor='w').grid(row=row, column=0, sticky='w')
        self.combo = ttk.Combobox(self, textvariable=self.var, values=names,
                                  width=9, state='readonly')
        self.combo.grid(row=row, column=1, sticky='w', padx=3)
        self.badge = _badge(self)
        self.badge.grid(row=row, column=3, sticky='e', padx=(6, 0))
        self.combo.bind('<<ComboboxSelected>>', lambda e: self._edited())
        self._names = names
        self._set_silent(value, 'default')

    def _code(self):
        name = self.var.get()
        return self.codes.get(name)

    def _set_silent(self, value, source):
        try:
            name = self._names[int(value)]
        except (IndexError, TypeError, ValueError):
            name = self._names[0]
        self.var.set(name)
        self.badge.configure(text=SOURCE_LABEL.get(source, source or ''),
                             foreground=SOURCE_COLOR.get(source, MUTED))

    def set(self, value, source):
        self._set_silent(value, source)

    def _edited(self):
        code = self._code()
        if code is not None:
            self.on_change(self.key, code)
            self.badge.configure(text=SOURCE_LABEL['user'], foreground=OK)

    def mark_error(self, text):
        self.badge.configure(text='!', foreground='#ff6b6b')


class BoosterRow(IntRow):
    """增能槽：数字仍可编辑，右侧显示映射名称；未命中只显示数字。"""

    def __init__(self, parent, label, key, value, lo, hi, on_change,
                 soft=None, width=6, row=0):
        super().__init__(parent, label, key, value, lo, hi, on_change,
                         soft=soft, width=width, row=row)
        self.name_label = ttk.Label(self, text='', style='Muted.TLabel', anchor='w')
        self.name_label.grid(row=row, column=4, sticky='w', padx=(6, 0))
        self._refresh_name()

    def _refresh_name(self):
        value = self._value()
        self.name_label.configure(text='' if value is None else D.fields.booster_label(value))

    def set(self, value, source):
        super().set(value, source)
        self._refresh_name()

    def _edited(self):
        super()._edited()
        self._refresh_name()


class EnumRow(ttk.Frame):
    """枚举字段（显示文字、写回原码）；未知码显示“未知（n）”且不擅自改值。"""

    def __init__(self, parent, label, key, value, mapping, on_change, row=0, width=18):
        super().__init__(parent)
        self.key = key
        self.on_change = on_change
        self.mapping = {int(k): v for k, v in (mapping or {}).items()}
        self.by_name = {v: k for k, v in self.mapping.items()}
        self.var = tk.StringVar()
        ttk.Label(self, text=label, width=11, anchor='w').grid(row=row, column=0, sticky='w')
        self.combo = ttk.Combobox(self, textvariable=self.var,
                                  values=[self.mapping[k] for k in sorted(self.mapping)],
                                  width=width, state='readonly')
        self.combo.grid(row=row, column=1, sticky='w', padx=3)
        self.badge = _badge(self)
        self.badge.grid(row=row, column=3, sticky='e', padx=(6, 0))
        self.combo.bind('<<ComboboxSelected>>', lambda e: self._edited())
        self._set_silent(value, 'default')

    def _set_silent(self, value, source):
        try:
            code = int(value)
        except (TypeError, ValueError):
            code = None
        text = self.mapping.get(code, '未知（%s）' % value)
        values = list(self.combo.cget('values') or [])
        if text not in values:
            values.append(text)
            self.combo.configure(values=values)
        self.var.set(text)
        self.badge.configure(text=SOURCE_LABEL.get(source, source or ''),
                             foreground=SOURCE_COLOR.get(source, MUTED))

    def set(self, value, source):
        self._set_silent(value, source)

    def _edited(self):
        code = self.by_name.get(self.var.get())
        if code is not None:
            self.on_change(self.key, code)
            self.badge.configure(text=SOURCE_LABEL['user'], foreground=OK)

    def mark_error(self, text):
        self.badge.configure(text='!', foreground='#ff6b6b')


class SearchComboRow(ttk.Frame):
    """国家/俱乐部：可搜索名称下拉；内部写原始 ID。"""

    def __init__(self, parent, label, key, value, mapping, on_change, row=0, width=28):
        super().__init__(parent)
        self.key = key
        self.on_change = on_change
        self.mapping = {int(k): v for k, v in (mapping or {}).items()}
        self.by_name = {v: k for k, v in self.mapping.items()}
        self.all_names = [self.mapping[k] for k in sorted(self.mapping)]
        self.var = tk.StringVar()
        ttk.Label(self, text=label, width=11, anchor='w').grid(row=row, column=0, sticky='w')
        self.combo = ttk.Combobox(self, textvariable=self.var, values=self.all_names,
                                  width=width, state='normal')
        self.combo.grid(row=row, column=1, sticky='w', padx=3)
        self.badge = _badge(self)
        self.badge.grid(row=row, column=3, sticky='e', padx=(6, 0))
        self.combo.bind('<<ComboboxSelected>>', lambda e: self._edited())
        self.combo.bind('<KeyRelease>', lambda e: self._filter())
        self._set_silent(value, 'default')

    def _set_silent(self, value, source):
        try:
            code = int(value)
        except (TypeError, ValueError):
            code = None
        text = self.mapping.get(code, '未知（%s）' % value)
        self.var.set(text)
        self.badge.configure(text=SOURCE_LABEL.get(source, source or ''),
                             foreground=SOURCE_COLOR.get(source, MUTED))

    def set(self, value, source):
        self._set_silent(value, source)

    def _filter(self):
        needle = (self.var.get() or '').strip()
        if not needle or needle.startswith('未知'):
            self.combo.configure(values=self.all_names)
            return
        hits = [name for name in self.all_names if needle.lower() in name.lower()]
        self.combo.configure(values=hits or self.all_names)

    def _edited(self):
        code = self.by_name.get(self.var.get())
        if code is not None:
            self.on_change(self.key, code)
            self.badge.configure(text=SOURCE_LABEL['user'], foreground=OK)

    def mark_error(self, text):
        self.badge.configure(text='!', foreground='#ff6b6b')


class ReadOnlyNameRow(ttk.Frame):
    """nation2/club2/youth_id：只读显示名称，不开放写入。"""

    def __init__(self, parent, label, key, value, mapping, row=0):
        super().__init__(parent)
        self.key = key
        self.mapping = {int(k): v for k, v in (mapping or {}).items()}
        ttk.Label(self, text=label, width=11, anchor='w').grid(row=row, column=0, sticky='w')
        self.var = tk.StringVar()
        ttk.Label(self, textvariable=self.var, foreground=MUTED, width=30,
                  anchor='w').grid(row=row, column=1, sticky='w', padx=3)
        self.badge = _badge(self)
        self.badge.grid(row=row, column=3, sticky='e', padx=(6, 0))
        self.set(value, 'card')

    def set(self, value, source='card'):
        try:
            code = int(value)
        except (TypeError, ValueError):
            code = None
        self.var.set(self.mapping.get(code, '未知（%s）' % value))
        self.badge.configure(text=SOURCE_LABEL.get(source, source or ''),
                             foreground=SOURCE_COLOR.get(source, MUTED))

    def mark_error(self, text):
        self.badge.configure(text='!', foreground='#ff6b6b')


class SkillPicker(ttk.Frame):
    """技能多选：搜索 + 滚动勾选（写 draft.skills 的完整列表）。"""

    def __init__(self, parent, on_change):
        super().__init__(parent)
        self.on_change = on_change
        self.vars = {}
        self._loading = False

        bar = ttk.Frame(self)
        bar.pack(fill='x')
        ttk.Label(bar, text='搜索', style='Muted.TLabel').pack(side='left')
        self.query = tk.StringVar()
        entry = ttk.Entry(bar, textvariable=self.query, width=16)
        entry.pack(side='left', padx=4)
        entry.bind('<KeyRelease>', lambda e: self._filter())
        ttk.Button(bar, text='全清', command=self._clear).pack(side='right')
        self.count = tk.StringVar(value='0')
        ttk.Label(bar, textvariable=self.count, style='Muted.TLabel').pack(side='right', padx=6)

        wrap = ttk.Frame(self)
        wrap.pack(fill='both', expand=True)
        self.canvas = tk.Canvas(wrap, height=150, highlightthickness=0,
                                bg=ttk.Style().lookup('TFrame', 'background') or '#1c1f27')
        scroll = ttk.Scrollbar(wrap, orient='vertical', command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=scroll.set)
        self.canvas.pack(side='left', fill='both', expand=True)
        scroll.pack(side='left', fill='y')
        self.inner = ttk.Frame(self.canvas)
        self._win = self.canvas.create_window((0, 0), window=self.inner, anchor='nw')
        self.inner.bind('<Configure>',
                        lambda e: self.canvas.configure(scrollregion=self.canvas.bbox('all')))

        for name in sorted(D.fields.SKILL_BITS):
            if name in D.fields.RESERVED_SKILLS:
                continue
            var = tk.BooleanVar(value=False)
            var.trace_add('write', lambda *a: self._toggled())
            box = ttk.Checkbutton(self.inner, text=D.fields.skill_label(name), variable=var)
            box.pack(anchor='w')
            self.vars[name] = (var, box)

    def load(self, names):
        self._loading = True
        current = set(names or [])
        for name, (var, _box) in self.vars.items():
            var.set(name in current)
        self._loading = False
        self._refresh_count()

    def _toggled(self):
        if self._loading:
            return
        chosen = sorted(name for name, (var, _box) in self.vars.items() if var.get())
        self.on_change(chosen)
        self._refresh_count()

    def _refresh_count(self):
        self.count.set('%d 项' % sum(1 for var, _b in self.vars.values() if var.get()))

    def _clear(self):
        self._loading = True
        for var, _box in self.vars.values():
            var.set(False)
        self._loading = False
        self.on_change([])
        self._refresh_count()

    def _filter(self):
        needle = (self.query.get() or '').strip().upper()
        for name, (_var, box) in self.vars.items():
            if not needle or needle in name.upper() or needle in D.fields.skill_label(name).upper():
                box.pack(anchor='w')
            else:
                box.pack_forget()


class ComPicker(ttk.Frame):
    """Com Skill（AI 比赛风格）8 项勾选。"""

    def __init__(self, parent, on_change):
        super().__init__(parent)
        self.on_change = on_change
        self.vars = {}
        self._loading = False
        names = sorted(D.fields.COM_SKILLS)
        for i, name in enumerate(names):
            var = tk.BooleanVar(value=False)
            var.trace_add('write', lambda *a: self._toggled())
            ttk.Checkbutton(self, text=name, variable=var).grid(
                row=i // 3, column=i % 3, sticky='w', padx=(0, 14))
            self.vars[name] = var

    def load(self, names):
        self._loading = True
        current = set(names or [])
        for name, var in self.vars.items():
            var.set(name in current)
        self._loading = False

    def _toggled(self):
        if self._loading:
            return
        self.on_change(sorted(name for name, var in self.vars.items() if var.get()))


class PhysicalEditor(ttk.Frame):
    """建模页专用：身体 3 项 + 外观 107 字段（同一份 Draft，不另存数据）。

    数据页不再重复这两块；建模 11 项仍由 ModelPage 的专用视图显示，
    外观 107 里也包含它们（这是外观表的完整视图）。
    """

    def __init__(self, parent, on_change=None):
        super().__init__(parent)
        self.draft = None
        self.on_change = on_change or (lambda *a: None)
        self._loading = False
        self.rows = {}
        self.app_rows = {}
        self.app_cats = {}
        self.app_names = {}

        body = Collapsible(self, '身体（身高 / 体重 / 年龄）', open_=True)
        body.pack(fill='x', pady=(0, 6))
        for key in ('height', 'weight', 'age'):
            lo, hi = D.field_bits(key)
            row = IntRow(body.body, D.RECORD_LABELS.get(key, key), key, 0, lo, hi,
                         self._write_record, soft=D.field_soft(key), row=0)
            row.pack(fill='x')
            self.rows['record.' + key] = row

        app = Collapsible(self, '外观 107 字段（模型 / 脸 / 发型 / 配件）', open_=True)
        app.pack(fill='x')
        cats = {'appearance_cat_body': '身体', 'appearance_cat_equip': '装备',
                'appearance_cat_face': '脸型', 'appearance_cat_eyes': '眼睛',
                'appearance_cat_eyebrows': '眉毛', 'appearance_cat_nose': '鼻子',
                'appearance_cat_mouth': '嘴', 'appearance_cat_ears': '耳朵',
                'appearance_cat_hair': '头发', 'appearance_cat_facialhair': '胡须'}
        self._cat_labels = cats
        bar = ttk.Frame(app.body)
        bar.pack(fill='x', pady=(2, 6))
        self.app_query = tk.StringVar()
        ttk.Label(bar, text='搜索', style='Muted.TLabel').pack(side='left')
        ent = ttk.Entry(bar, textvariable=self.app_query, width=18)
        ent.pack(side='left', padx=(4, 8))
        ent.bind('<KeyRelease>', lambda e: self._apply_app_filter())
        self.app_cat = tk.StringVar(value='全部')
        cat_values = ['全部'] + [cats.get(c, c) for c in sorted({v[2] for v in D.appearance.FIELDS.values()})]
        sel = ttk.Combobox(bar, textvariable=self.app_cat, state='readonly', width=10,
                           values=cat_values)
        sel.pack(side='left')
        sel.bind('<<ComboboxSelected>>', lambda e: self._apply_app_filter())
        for key in sorted(D.appearance.FIELDS):
            _bit, _width, _cat, name = D.appearance.FIELDS[key]
            alo, ahi = D.appearance_hard(key)
            row = IntRow(app.body, D.MODEL_LABELS.get(key, name), key, 0, alo, ahi,
                         self._write_appearance, width=4, row=0)
            row.pack(fill='x')
            self.rows['appearance.' + key] = row
            self.app_rows[key] = row
            self.app_cats[key] = cats.get(_cat, _cat)
            self.app_names[key] = ('%s %s' % (key, name)).lower()

    def _apply_app_filter(self):
        needle = (self.app_query.get() or '').strip().lower()
        chosen = self.app_cat.get()
        for key, row in self.app_rows.items():
            ok = (chosen in ('全部', '') or self.app_cats.get(key) == chosen)
            ok = ok and (not needle or needle in self.app_names.get(key, key))
            if ok:
                if not row.winfo_manager():
                    row.pack(fill='x')
            else:
                row.pack_forget()

    # ---------------------------------------------------------------- 写入
    def _write_record(self, key, value):
        if self._loading or self.draft is None:
            return
        D.set_value(self.draft, 'record.' + key, value, 'user')
        self.draft.dirty = True
        self.on_change('record.' + key)

    def _write_appearance(self, key, value):
        if self._loading or self.draft is None:
            return
        D.set_value(self.draft, 'appearance.' + key, value, 'user')
        self.draft.dirty = True
        self.on_change('appearance.' + key)

    def load(self, draft):
        """把草稿灌进控件（不触发写回）。draft 可以是 None。"""
        self.draft = draft
        self._loading = True
        try:
            for path, row in self.rows.items():
                group, _, key = path.partition('.')
                if draft is None:
                    value, source = 0, 'default'
                elif group == 'record':
                    value = (draft.record or {}).get(key, 0)
                    source = D.source_of(draft, path)
                else:
                    value = (draft.appearance or {}).get(key, 0)
                    source = D.source_of(draft, path)
                row.set(value, source)
        finally:
            self._loading = False


class ScrollFrame(ttk.Frame):
    """固定高度的滚动容器（数据页字段多，不能把窗口撑爆）。"""

    def __init__(self, parent, height=380):
        super().__init__(parent)
        self.canvas = tk.Canvas(self, height=height, highlightthickness=0,
                                bg=ttk.Style().lookup('TFrame', 'background') or '#1c1f27')
        scroll = ttk.Scrollbar(self, orient='vertical', command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=scroll.set)
        self.canvas.pack(side='left', fill='both', expand=True)
        scroll.pack(side='left', fill='y')
        self.body = ttk.Frame(self.canvas)
        self._win = self.canvas.create_window((0, 0), window=self.body, anchor='nw')
        self.body.bind('<Configure>', lambda e: self.canvas.configure(
            scrollregion=self.canvas.bbox('all')))
        # 内容宽度跟随画布宽度：窗口放大/最大化时画布直接铺满，而不是只占请求宽度
        self.canvas.bind('<Configure>', lambda e: self.canvas.itemconfigure(
            self._win, width=e.width))
        self.canvas.bind('<Enter>', lambda e: self.canvas.bind_all('<MouseWheel>', self._wheel))
        self.canvas.bind('<Leave>', lambda e: self.canvas.unbind_all('<MouseWheel>'))

    def _wheel(self, event):
        # 内容装得下时滚轮不要动页面；只有真的超出可视高度才滚动画布
        if self.body.winfo_reqheight() <= self.canvas.winfo_height():
            self.canvas.yview_moveto(0)
            return 'break'
        self.canvas.yview_scroll(-1 if event.delta > 0 else 1, 'units')
        return 'break'


class DraftEditor(ttk.Frame):
    """草稿数据页主编器：记录 36 项 + 适性 13 + 技能 + Com（26 属性在原有网格里）。

    身体（身高/体重/年龄）与外观 107 字段已移到建模页（`PhysicalEditor`）。
    """

    def __init__(self, parent, on_change=None):
        super().__init__(parent)
        self.draft = None
        self.on_change = on_change or (lambda *a: None)
        self._loading = False
        self.rows = {}          # path -> row
        self._sections = {}
        self._scroll = ScrollFrame(self)
        self._scroll.pack(fill='both', expand=True)
        host = self._scroll.body

        ttk.Label(host, text='草稿字段（改了就存进内存草稿，不写盘；徽标 = 数据来源）',
                  style='Muted.TLabel').pack(anchor='w', pady=(8, 2))

        for idx, (title, keys) in enumerate(D.RECORD_GROUPS):
            if title == '身体':
                continue                    # 身高/体重/年龄 已移到建模页
            open_ = title in ('位置', '状态')
            box = Collapsible(host, title + '（%d）' % len(keys), open_=open_)
            box.pack(fill='x', anchor='w')
            body = box.body
            for key in keys:
                lo, hi = D.field_bits(key)
                official = D.fields.RANGES.get(key)
                if official:
                    lo, hi = official        # GUI 输入框按官方有效域（如 injury/form 0..2）
                soft = D.field_soft(key)
                if key == 'position':
                    row = ChoiceRow(body, D.RECORD_LABELS[key], key, 0,
                                    POSITION_NAMES, D.fields.POSITION_CODES,
                                    self._write_int, row=0)
                elif key == 'nation':
                    row = SearchComboRow(body, D.RECORD_LABELS[key], key, 0,
                                         identity_map('nations'), self._write_int, row=0)
                elif key == 'club':
                    row = SearchComboRow(body, D.RECORD_LABELS[key], key, 0,
                                         identity_map('clubs'), self._write_int, row=0)
                elif key == 'nation2':
                    row = ReadOnlyNameRow(body, D.RECORD_LABELS[key], key, 0,
                                          identity_map('nations'), row=0)
                elif key in ('club2', 'youth_id'):
                    row = ReadOnlyNameRow(body, D.RECORD_LABELS[key], key, 0,
                                          identity_map('clubs'), row=0)
                elif key in ('booster0', 'booster1', 'booster2'):
                    row = BoosterRow(body, D.RECORD_LABELS.get(key, key), key, 0,
                                     lo, hi, self._write_int, soft=soft, row=0)
                elif enum_for(key):
                    row = EnumRow(body, D.RECORD_LABELS.get(key, key), key, 0,
                                  enum_for(key), self._write_int, row=0)
                else:
                    row = IntRow(body, D.RECORD_LABELS.get(key, key), key, 0, lo, hi,
                                 self._write_int, soft=soft, row=0)
                row.pack(fill='x')
                self.rows['record.' + key] = row

        apt_box = Collapsible(host, '位置适性（13）', open_=False)
        apt_box.pack(fill='x', anchor='w')
        for key in D.fields.APTITUDES:
            if enum_for('apt'):
                row = EnumRow(apt_box.body, key, key, 0, enum_for('apt'),
                              self._write_apt, width=5, row=0)
            else:
                row = IntRow(apt_box.body, key, key, 0, 0, 2, self._write_apt,
                             width=4, row=0)
            row.pack(fill='x')
            self.rows['apt.' + key] = row

        skill_box = Collapsible(host, '球员技巧', open_=False)
        skill_box.pack(fill='x', anchor='w')
        self.skills = SkillPicker(skill_box.body, self._write_skills)
        self.skills.pack(fill='both', expand=True, pady=(2, 4))

        com_box = Collapsible(host, 'Com Skill（AI 比赛风格）', open_=False)
        com_box.pack(fill='x', anchor='w')
        self.com = ComPicker(com_box.body, self._write_com)
        self.com.pack(fill='x', pady=(2, 4))

    # ---------------------------------------------------------------- 读写
    def _guarded(self, fn, *args):
        if self._loading:
            return
        fn(*args)

    def _write_int(self, key, value):
        self._guarded(self._write_field, 'record.' + key, value)

    def _write_apt(self, key, value):
        self._guarded(self._write_field, 'apt.' + key, value)

    def _write_field(self, path, value):
        D.set_value(self.draft, path, value, 'user')
        self.draft.dirty = True
        self.on_change(path)

    def _write_skills(self, names):
        if self._loading:
            return
        self.draft.skills = list(names)
        self.draft.sources['skills'] = 'user'
        self.draft.dirty = True
        self.on_change('skills')

    def _write_com(self, names):
        if self._loading:
            return
        self.draft.com = list(names)
        self.draft.sources['com'] = 'user'
        self.draft.dirty = True
        self.on_change('com')

    def load(self, draft):
        """把草稿灌进控件（不触发写回）。"""
        self.draft = draft
        self._loading = True
        try:
            for path, row in self.rows.items():
                group, _, key = path.partition('.')
                if group == 'record':
                    value = (draft.record or {}).get(key, 0)
                elif group == 'appearance':
                    value = (draft.appearance or {}).get(key, 0)
                else:
                    value = (draft.apt or {}).get(key, 0)
                row.set(value, D.source_of(draft, path))
            self.skills.load(draft.skills or [])
            self.com.load(draft.com or [])
        finally:
            self._loading = False

    def mark(self, result):
        """把 lab.validate_draft 的错误落到具体字段上。"""
        bad = ' '.join(result.get('errors') or [])
        for path, row in self.rows.items():
            key = path.split('.', 1)[1]
            if key in bad:
                row.mark_error(bad)


class RecordEditor(ttk.Frame):
    """改版数据页左栏：记录字段分组（不含身体 3 项与增能槽，它们在别处）。"""

    def __init__(self, parent, on_change=None):
        super().__init__(parent)
        self.draft = None
        self.on_change = on_change or (lambda *a: None)
        self._loading = False
        self.rows = {}
        for title, keys in D.RECORD_GROUPS:
            if title == '身体':
                continue
            keys = tuple(k for k in keys if k not in ('booster0', 'booster1', 'booster2'))
            open_ = title in ('位置', '状态')
            box = Collapsible(self, title + '（%d）' % len(keys), open_=open_)
            box.pack(fill='x', anchor='w')
            for key in keys:
                lo, hi = D.field_bits(key)
                official = D.fields.RANGES.get(key)
                if official:
                    lo, hi = official
                soft = D.field_soft(key)
                if key == 'position':
                    row = ChoiceRow(box.body, D.RECORD_LABELS[key], key, 0,
                                    POSITION_NAMES, D.fields.POSITION_CODES,
                                    self._write_int, row=0)
                elif key == 'nation':
                    row = SearchComboRow(box.body, D.RECORD_LABELS[key], key, 0,
                                         identity_map('nations'), self._write_int, row=0)
                elif key == 'club':
                    row = SearchComboRow(box.body, D.RECORD_LABELS[key], key, 0,
                                         identity_map('clubs'), self._write_int, row=0)
                elif key == 'nation2':
                    row = ReadOnlyNameRow(box.body, D.RECORD_LABELS[key], key, 0,
                                          identity_map('nations'), row=0)
                elif key in ('club2', 'youth_id'):
                    row = ReadOnlyNameRow(box.body, D.RECORD_LABELS[key], key, 0,
                                          identity_map('clubs'), row=0)
                elif enum_for(key):
                    row = EnumRow(box.body, D.RECORD_LABELS.get(key, key), key, 0,
                                  enum_for(key), self._write_int, row=0)
                else:
                    row = IntRow(box.body, D.RECORD_LABELS.get(key, key), key, 0, lo, hi,
                                 self._write_int, soft=soft, row=0)
                row.pack(fill='x')
                self.rows['record.' + key] = row

    def _guarded(self, fn, *args):
        if self._loading:
            return
        fn(*args)

    def _write_int(self, key, value):
        self._guarded(self._write_field, 'record.' + key, value)

    def _write_field(self, path, value):
        D.set_value(self.draft, path, value, 'user')
        self.draft.dirty = True
        self.on_change(path)

    def load(self, draft):
        self.draft = draft
        self._loading = True
        try:
            for path, row in self.rows.items():
                value = ((draft.record or {}).get(path.split('.', 1)[1], 0)
                         if draft is not None else 0)
                row.set(value, D.source_of(draft, path) if draft is not None else 'default')
        finally:
            self._loading = False

    def mark(self, result):
        bad = ' '.join(result.get('errors') or [])
        for path, row in self.rows.items():
            key = path.split('.', 1)[1]
            if key in bad:
                row.mark_error(bad)


class SideEditor(ttk.Frame):
    """改版数据页右栏：位置适性 / 增能槽 / 球员技巧 / Com Skill。"""

    def __init__(self, parent, on_change=None):
        super().__init__(parent)
        self.draft = None
        self.on_change = on_change or (lambda *a: None)
        self._loading = False
        self.rows = {}

        apt_box = Collapsible(self, '位置适性（13）', open_=True)
        apt_box.pack(fill='x', anchor='w')
        grid = ttk.Frame(apt_box.body)
        grid.pack(fill='x')
        for i, key in enumerate(D.fields.APTITUDES):
            if enum_for('apt'):
                row = EnumRow(grid, key, key, 0, enum_for('apt'), self._write_apt,
                              width=5)
            else:
                row = IntRow(grid, key, key, 0, 0, 2, self._write_apt, width=4)
            row.grid(row=i // 2, column=i % 2, sticky='w', padx=(0, 8), pady=1)
            self.rows['apt.' + key] = row

        b_box = Collapsible(self, '增能槽（3）', open_=True)
        b_box.pack(fill='x', anchor='w')
        for key in ('booster0', 'booster1', 'booster2'):
            lo, hi = D.field_bits(key)
            row = BoosterRow(b_box.body, D.RECORD_LABELS.get(key, key), key, 0,
                             lo, hi, self._write_booster, row=0)
            row.pack(fill='x')
            self.rows['record.' + key] = row

        skill_box = Collapsible(self, '球员技巧', open_=False)
        skill_box.pack(fill='x', anchor='w')
        self.skills = SkillPicker(skill_box.body, self._write_skills)
        self.skills.pack(fill='both', expand=True, pady=(2, 4))

        com_box = Collapsible(self, 'Com Skill（AI 比赛风格）', open_=False)
        com_box.pack(fill='x', anchor='w')
        self.com = ComPicker(com_box.body, self._write_com)
        self.com.pack(fill='x', pady=(2, 4))

    def _write_apt(self, key, value):
        if self._loading:
            return
        D.set_value(self.draft, 'apt.' + key, value, 'user')
        self.draft.dirty = True
        self.on_change('apt.' + key)

    def _write_booster(self, key, value):
        if self._loading:
            return
        D.set_value(self.draft, 'record.' + key, value, 'user')
        self.draft.dirty = True
        self.on_change('record.' + key)

    def _write_skills(self, names):
        if self._loading or self.draft is None:
            return
        self.draft.skills = list(names)
        self.draft.sources['skills'] = 'user'
        self.draft.dirty = True
        self.on_change('skills')

    def _write_com(self, names):
        if self._loading or self.draft is None:
            return
        self.draft.com = list(names)
        self.draft.sources['com'] = 'user'
        self.draft.dirty = True
        self.on_change('com')

    def load(self, draft):
        self.draft = draft
        self._loading = True
        try:
            for path, row in self.rows.items():
                group, _, key = path.partition('.')
                if draft is None:
                    value, source = 0, 'default'
                elif group == 'record':
                    value = (draft.record or {}).get(key, 0)
                    source = D.source_of(draft, path)
                else:
                    value = (draft.apt or {}).get(key, 0)
                    source = D.source_of(draft, path)
                row.set(value, source)
            self.skills.load(draft.skills or [] if draft is not None else [])
            self.com.load(draft.com or [] if draft is not None else [])
        finally:
            self._loading = False

    def mark(self, result):
        bad = ' '.join(result.get('errors') or [])
        for path, row in self.rows.items():
            key = path.split('.', 1)[1]
            if key in bad:
                row.mark_error(bad)
