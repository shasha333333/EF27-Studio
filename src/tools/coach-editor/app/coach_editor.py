# -*- coding: utf-8 -*-
r"""教练修改器（独立工具，界面风格对齐加卡器）

- 增能：只覆盖有变化的槽位（当前两个），或新建增能条目（写进 cpk 表，作为组件保留）
- 联动：只覆盖有变化的槽位（当前两个），或新建联动，带效果/说明
- 战术：6 项熟练度 0~99，序号从 0 开始
- 头像：优先读 `_data\cue` 缓存；V3 缺缓存时按需用 cue4parse 导出 `Symbol/Coach/coach_<id>_`

启动：双击根目录 `打开教练修改器.cmd`，或
    python -B work\\ef27-coach-editor\\app\\coach_editor.py
"""
import os
import sys
import tkinter as tk
from tkinter import messagebox, ttk

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import coach_store as store  # noqa: E402
import extra_boosters  # noqa: E402

VERSION = '0.6.0'

# 与加卡器一致的暗色配色
C = {
    'bg': '#11151c', 'panel': '#181e28', 'field': '#222b39', 'hover': '#2b3647',
    'border': '#2e394b', 'text': '#e6ebf2', 'muted': '#8f9db3', 'zebra': '#1c2330',
    'accent': '#35c77a', 'accent_hi': '#52d891', 'accent_fg': '#06180e',
    'select': '#23704d', 'warn': '#f0b14a', 'danger': '#f27474',
}


def _ui_theme(root):
    from tkinter import font as tkfont
    families = set(tkfont.families(root))
    family = next((f for f in ('Microsoft YaHei UI', '微软雅黑', 'Microsoft YaHei') if f in families),
                  tkfont.nametofont('TkDefaultFont').actual('family'))
    for name in ('TkDefaultFont', 'TkTextFont', 'TkHeadingFont', 'TkMenuFont'):
        tkfont.nametofont(name).configure(family=family, size=10)

    root.configure(bg=C['bg'])
    st = ttk.Style(root)
    st.theme_use('clam')
    st.configure('.', background=C['bg'], foreground=C['text'], bordercolor=C['border'],
                 lightcolor=C['border'], darkcolor=C['border'], troughcolor=C['bg'],
                 focuscolor=C['accent'], selectbackground=C['select'], selectforeground='#ffffff',
                 fieldbackground=C['field'], arrowcolor=C['muted'])
    st.configure('TFrame', background=C['bg'])
    st.configure('Panel.TFrame', background=C['panel'])
    st.configure('TLabel', background=C['bg'], foreground=C['text'])
    st.configure('Muted.TLabel', background=C['bg'], foreground=C['muted'])
    st.configure('Panel.TLabel', background=C['panel'], foreground=C['text'])
    st.configure('PanelMuted.TLabel', background=C['panel'], foreground=C['muted'])
    st.configure('Title.TLabel', background=C['bg'], foreground='#e5c88d',
                 font=(family, 14, 'bold'))
    st.configure('TButton', background=C['field'], foreground=C['text'], borderwidth=1,
                 padding=(12, 5), focusthickness=1)
    st.map('TButton', background=[('pressed', C['select']), ('active', C['hover'])],
           bordercolor=[('focus', C['accent'])])
    st.configure('Accent.TButton', background=C['accent'], foreground=C['accent_fg'],
                 font=(family, 10, 'bold'), padding=(14, 6))
    st.map('Accent.TButton', background=[('active', C['accent_hi'])])
    st.configure('TNotebook', background=C['bg'], borderwidth=0, tabmargins=(0, 6, 0, 0))
    st.configure('TNotebook.Tab', background=C['panel'], foreground=C['muted'], padding=(14, 6))
    # 选中的页签要变大（字更大 + padding 更大），未选中的保持小
    st.map('TNotebook.Tab',
           background=[('selected', C['field'])],
           foreground=[('selected', C['text'])],
           font=[('selected', (family, 12, 'bold'))],
           padding=[('selected', (20, 10)), ('active', (16, 7))])
    st.configure('Treeview', background=C['panel'], fieldbackground=C['panel'], foreground=C['text'],
                 borderwidth=0, rowheight=24)
    st.map('Treeview', background=[('selected', C['select'])])
    st.configure('Treeview.Heading', background=C['field'], foreground=C['muted'], relief='flat')
    st.configure('TCombobox', fieldbackground=C['field'], background=C['field'],
                 foreground=C['text'], selectbackground=C['field'], selectforeground=C['text'])
    st.map('TCombobox', fieldbackground=[('readonly', C['field'])])
    st.configure('TSpinbox', fieldbackground=C['field'], background=C['field'], foreground=C['text'])
    st.configure('Locked.TCombobox', fieldbackground=C['panel'], background=C['panel'],
                 foreground=C['muted'], arrowcolor=C['border'],
                 selectbackground=C['panel'], selectforeground=C['muted'])
    st.map('Locked.TCombobox', fieldbackground=[('disabled', C['panel'])],
           background=[('disabled', C['panel'])], foreground=[('disabled', C['muted'])],
           arrowcolor=[('disabled', C['border'])])
    st.configure('Locked.TSpinbox', fieldbackground=C['panel'], background=C['panel'],
                 foreground=C['muted'], arrowcolor=C['border'])
    st.map('Locked.TSpinbox', fieldbackground=[('disabled', C['panel'])],
           background=[('disabled', C['panel'])], foreground=[('disabled', C['muted'])])
    st.configure('TEntry', fieldbackground=C['field'], foreground=C['text'], insertcolor=C['text'])
    st.configure('Horizontal.TSeparator', background=C['border'])
    return family


class ToolTip:
    """鼠标悬停提示（Tk 没有自带）。"""

    def __init__(self, widget, text):
        self.widget = widget
        self.text = text
        self.tip = None
        widget.bind('<Enter>', self.show, add='+')
        widget.bind('<Leave>', self.hide, add='+')

    def show(self, _event=None):
        if self.tip or not self.text:
            return
        x = self.widget.winfo_rootx() + 8
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 6
        self.tip = tk.Toplevel(self.widget)
        self.tip.wm_overrideredirect(True)
        self.tip.wm_geometry('+%d+%d' % (x, y))
        tk.Label(self.tip, text=self.text, bg='#222b39', fg='#e6ebf2', bd=1, relief='solid',
                 padx=8, pady=4, wraplength=280, justify='left',
                 font=('Microsoft YaHei UI', 9)).pack()

    def hide(self, _event=None):
        if self.tip:
            self.tip.destroy()
            self.tip = None


class Dialog(tk.Toplevel):
    def __init__(self, master, title):
        super().__init__(master)
        self.title(title)
        self.configure(bg=C['bg'])
        self.transient(master)
        self.resizable(False, False)
        body = tk.Frame(self, bg=C['bg'], padx=16, pady=14)
        body.pack(fill='both', expand=True)
        self.build(body)
        bar = tk.Frame(self, bg=C['bg'], padx=16, pady=12)
        bar.pack(fill='x')
        ttk.Button(bar, text='取消', command=self.destroy).pack(side='right')
        ttk.Button(bar, text='确定', style='Accent.TButton', command=self.ok).pack(side='right', padx=8)
        self.grab_set()
        self.result = None

    def build(self, frame):
        raise NotImplementedError

    def apply(self):
        raise NotImplementedError

    def ok(self):
        try:
            self.apply()
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror('出错了', str(exc), parent=self)
            return
        self.destroy()

    def _label(self, parent, text, row, col=0):
        tk.Label(parent, text=text, bg=C['bg'], fg=C['muted']).grid(
            row=row, column=col, sticky='w', pady=3)


class NewBooster(Dialog):
    def __init__(self, master, existing):
        self.existing = existing
        self.lo, self.hi = store.booster_range()
        self.free = store.free_booster_ids(existing, self.lo, self.hi)
        super().__init__(master, '新建增能')

    def build(self, f):
        default = ''
        if self.free:
            try:
                default = str(store.next_booster_id(self.existing))
            except Exception:
                default = str(self.free[0])
        self.vid = tk.StringVar(value=default)
        self.vamount = tk.IntVar(value=2)
        attrs = store.attributes()
        self.attr_names = ['%d %s' % (k, v) for k, v in sorted(attrs.items())]
        self.vattr = tk.StringVar(value=self.attr_names[0] if self.attr_names else '1')

        self._label(f, '编号（只允许区间内空号）', 0)
        ttk.Combobox(f, textvariable=self.vid, values=[str(i) for i in self.free],
                     state='readonly', width=10).grid(row=0, column=1, sticky='w')
        self._label(f, '加成量（1~31）', 1)
        ttk.Spinbox(f, from_=1, to=31, textvariable=self.vamount, width=8).grid(row=1, column=1, sticky='w')
        self._label(f, '属性', 2)
        ttk.Combobox(f, textvariable=self.vattr, values=self.attr_names, state='readonly',
                     width=28).grid(row=2, column=1, sticky='w')
        tk.Label(f, text='当前编号区间 %d~%d（区间内空号 %d 个，可在增能页改）。\n'
                         '默认接着上次新增 +1；跳过这些号是为了避开作者后续可能占用的区域。\n'
                         '新编号在游戏里名称可能为空（文案按 id 写死），效果正常。'
                         % (self.lo, self.hi, len(self.free)),
                 bg=C['bg'], fg=C['warn'], wraplength=360, justify='left').grid(
            row=3, column=0, columnspan=2, sticky='w', pady=(10, 0))

    def apply(self):
        if not self.free:
            raise RuntimeError('区间 %d~%d 已满，先去增能页改区间' % (self.lo, self.hi))
        bid = int(self.vid.get())
        if bid not in self.free:
            raise RuntimeError('编号 %d 不在区间 %d~%d 的空号里' % (bid, self.lo, self.hi))
        attr = int(self.vattr.get().split(' ', 1)[0])
        self.result = store.create_booster(bid, self.vamount.get(), attr)


class ModifyBooster(Dialog):
    """在已有增能里滚动选择一条，改它的加成量/属性（写同名组件覆盖）。"""

    def __init__(self, master, boosters):
        self.boosters = boosters
        self.ids = sorted(boosters)
        super().__init__(master, '修改增能')

    def build(self, f):
        tk.Label(f, text='选择要修改的增能（列表可滚动，共 %d 条）' % len(self.ids),
                 bg=C['bg'], fg=C['muted']).grid(row=0, column=0, columnspan=2, sticky='w')
        box = tk.Frame(f, bg=C['bg'])
        box.grid(row=1, column=0, columnspan=2, sticky='we', pady=(6, 8))
        self.listbox = tk.Listbox(box, height=12, width=38, bg=C['field'], fg=C['text'],
                                  selectbackground=C['select'], selectforeground='#ffffff',
                                  relief='flat', highlightthickness=0, activestyle='none',
                                  exportselection=False)   # 不设这个，焦点移到别的控件选中会丢
        self.listbox.pack(side='left', fill='both', expand=True)
        bar = ttk.Scrollbar(box, orient='vertical', command=self.listbox.yview)
        bar.pack(side='right', fill='y')
        self.listbox.configure(yscrollcommand=bar.set)
        for bid in self.ids:
            info = self.boosters[bid]
            self.listbox.insert('end', '%s  ·  %s' % (bid, store.booster_summary(info)))
        self.listbox.bind('<<ListboxSelect>>', lambda _e: self.on_pick())
        self.listbox.selection_set(0)
        self.selected_id = self.ids[0] if self.ids else None

        attrs = store.attributes()
        self.attr_names = ['%d %s' % (k, v) for k, v in sorted(attrs.items())]
        self.vamount = tk.IntVar(value=1)
        self.vattr = tk.StringVar(value=self.attr_names[0] if self.attr_names else '1')
        self._label(f, '加成量（1~31）', 2)
        ttk.Spinbox(f, from_=1, to=31, textvariable=self.vamount, width=8).grid(row=2, column=1, sticky='w')
        self._label(f, '属性', 3)
        ttk.Combobox(f, textvariable=self.vattr, values=self.attr_names, state='readonly',
                     width=28).grid(row=3, column=1, sticky='w')
        self.preview = tk.Label(f, text='', bg=C['bg'], fg=C['muted'], justify='left',
                                wraplength=360, anchor='w')
        self.preview.grid(row=4, column=0, columnspan=2, sticky='w', pady=(8, 0))
        self.on_pick()

    def current_id(self):
        sel = self.listbox.curselection()
        if sel:
            self.selected_id = self.ids[sel[0]]
        return getattr(self, 'selected_id', None)

    def on_pick(self):
        bid = self.current_id()
        if bid is None:
            return
        info = self.boosters[bid]
        self.vamount.set(int(info['amount']))
        idx = int(info['attribute'])
        for name in self.attr_names:
            if name.split(' ', 1)[0] == str(idx):
                self.vattr.set(name)
                break
        self.preview.configure(text='当前：%s\n改为上面的值后点「确定」写入 cpk（会重放组件并同步登记）。'
                               % store.booster_summary(info))

    def apply(self):
        bid = self.current_id()
        if bid is None:
            raise RuntimeError('先选一条增能')
        attr = int(self.vattr.get().split(' ', 1)[0])
        self.result = store.update_booster(bid, self.vamount.get(), attr)


class NewLink(Dialog):
    def __init__(self, master, existing):
        self.existing = existing
        self.lo, self.hi = store.link_range()
        self.free = store.free_link_ids(existing)
        super().__init__(master, '新建联动')

    def build(self, f):
        names = ['%d %s' % (i, store.style_label(i)) for i in sorted(store.styles())]
        default = ''
        if self.free:
            try:
                default = str(store.next_link_id(self.existing))
            except Exception:
                default = str(self.free[0])
        self.vid = tk.StringVar(value=default)
        self.vsrc = tk.StringVar(value=names[0] if names else '')
        self.vsrcpos = tk.StringVar()
        self.vtgt = tk.StringVar(value=names[0] if names else '')
        self.vtgtpos = tk.StringVar()
        self.vcond = tk.BooleanVar(value=False)

        self._label(f, '编号（只允许区间内空号）', 0)
        ttk.Combobox(f, textvariable=self.vid, values=[str(i) for i in self.free],
                     state='readonly', width=10).grid(row=0, column=1, sticky='w')
        self._label(f, '核心风格', 1)
        self.cb_src_style = ttk.Combobox(f, textvariable=self.vsrc, values=names,
                                         state='readonly', width=30)
        self.cb_src_style.grid(row=1, column=1, sticky='w')
        self._label(f, '核心位置', 2)
        self.cb_srcpos = ttk.Combobox(f, textvariable=self.vsrcpos, state='readonly', width=30)
        self.cb_srcpos.grid(row=2, column=1, sticky='w')
        self._label(f, '关键风格', 3)
        self.cb_tgt_style = ttk.Combobox(f, textvariable=self.vtgt, values=names,
                                         state='readonly', width=30)
        self.cb_tgt_style.grid(row=3, column=1, sticky='w')
        self._label(f, '关键位置', 4)
        self.cb_tgtpos = ttk.Combobox(f, textvariable=self.vtgtpos, state='readonly', width=30)
        self.cb_tgtpos.grid(row=4, column=1, sticky='w')
        tk.Checkbutton(f, text='双人联动（bit46）', variable=self.vcond, bg=C['bg'], fg=C['text'],
                       activebackground=C['bg'], activeforeground=C['text'],
                       selectcolor=C['field']).grid(row=5, column=0, columnspan=2, sticky='w', pady=6)
        tk.Label(f, text='当前位置区间 %d~%d（区间内空号 %d 个，可在联动页改）。\n'
                         '位置下拉只列该风格在游戏里允许的位置组；「不限」= 不限制位置。\n'
                         '新编号在游戏里名称/跑位图可能为空，触发效果正常。'
                         % (self.lo, self.hi, len(self.free)),
                 bg=C['bg'], fg=C['warn'], wraplength=380, justify='left').grid(
            row=6, column=0, columnspan=2, sticky='w', pady=(8, 0))

        self._src_choices = []
        self._tgt_choices = []
        self.cb_src_style.bind('<<ComboboxSelected>>', lambda _e: self.refresh_positions('src'))
        self.cb_tgt_style.bind('<<ComboboxSelected>>', lambda _e: self.refresh_positions('tgt'))
        self.refresh_positions('src')
        self.refresh_positions('tgt')

    def _style_id(self, which):
        var = self.vsrc if which == 'src' else self.vtgt
        return int(var.get().split(' ', 1)[0])

    def refresh_positions(self, which):
        choices = store.position_choices(self._style_id(which))
        if which == 'src':
            self._src_choices = choices
            self.cb_srcpos['values'] = [label for _g, label in choices]
            self.vsrcpos.set(choices[0][1] if choices else '不限')
        else:
            self._tgt_choices = choices
            self.cb_tgtpos['values'] = [label for _g, label in choices]
            self.vtgtpos.set(choices[0][1] if choices else '不限')

    def _picked_positions(self, which):
        var = self.vsrcpos if which == 'src' else self.vtgtpos
        choices = self._src_choices if which == 'src' else self._tgt_choices
        for group, label in choices:
            if label == var.get():
                return set(group)
        return set()

    def apply(self):
        if not self.free:
            raise RuntimeError('区间 %d~%d 已满，先去联动页改区间' % (self.lo, self.hi))
        lid = int(self.vid.get())
        if lid not in self.free:
            raise RuntimeError('编号 %d 不在区间 %d~%d 的空号里' % (lid, self.lo, self.hi))
        src_style = self._style_id('src')
        tgt_style = self._style_id('tgt')
        try:
            res = store.create_link(lid, src_style, self._picked_positions('src'),
                                    tgt_style, self._picked_positions('tgt'), self.vcond.get())
        except SystemExit as exc:
            raise RuntimeError(str(exc)) from None
        self.result = res


class ModifyLink(Dialog):
    """在已有联动里滚动选择一条，改核心/关键风格与位置。"""

    def __init__(self, master, links):
        self.links = links
        self.ids = sorted(links)
        self.style_names = ['%d %s' % (i, store.style_label(i)) for i in sorted(store.styles())]
        super().__init__(master, '修改联动')

    def build(self, f):
        tk.Label(f, text='选择要修改的联动（列表可滚动，共 %d 条）' % len(self.ids),
                 bg=C['bg'], fg=C['muted']).grid(row=0, column=0, columnspan=2, sticky='w')
        box = tk.Frame(f, bg=C['bg'])
        box.grid(row=1, column=0, columnspan=2, sticky='we', pady=(6, 8))
        self.listbox = tk.Listbox(box, height=10, width=46, bg=C['field'], fg=C['text'],
                                  selectbackground=C['select'], selectforeground='#ffffff',
                                  relief='flat', highlightthickness=0, activestyle='none',
                                  exportselection=False)
        self.listbox.pack(side='left', fill='both', expand=True)
        bar = ttk.Scrollbar(box, orient='vertical', command=self.listbox.yview)
        bar.pack(side='right', fill='y')
        self.listbox.configure(yscrollcommand=bar.set)
        for lid in self.ids:
            self.listbox.insert('end', '%s  ·  %s' % (lid, store.link_summary(self.links[lid])))
        self.listbox.bind('<<ListboxSelect>>', lambda _e: self.on_pick())
        self.listbox.selection_set(0)
        self.selected_id = self.ids[0] if self.ids else None

        self.vsrc = tk.StringVar()
        self.vsrcpos = tk.StringVar()
        self.vtgt = tk.StringVar()
        self.vtgtpos = tk.StringVar()
        self.vcond = tk.BooleanVar(value=False)
        self._src_choices = []
        self._tgt_choices = []
        self._label(f, '核心风格', 2)
        self.cb_src_style = ttk.Combobox(f, textvariable=self.vsrc, values=self.style_names,
                                         state='readonly', width=30)
        self.cb_src_style.grid(row=2, column=1, sticky='w')
        self._label(f, '核心位置', 3)
        self.cb_srcpos = ttk.Combobox(f, textvariable=self.vsrcpos, state='readonly', width=30)
        self.cb_srcpos.grid(row=3, column=1, sticky='w')
        self._label(f, '关键风格', 4)
        self.cb_tgt_style = ttk.Combobox(f, textvariable=self.vtgt, values=self.style_names,
                                         state='readonly', width=30)
        self.cb_tgt_style.grid(row=4, column=1, sticky='w')
        self._label(f, '关键位置', 5)
        self.cb_tgtpos = ttk.Combobox(f, textvariable=self.vtgtpos, state='readonly', width=30)
        self.cb_tgtpos.grid(row=5, column=1, sticky='w')
        tk.Checkbutton(f, text='双人联动（bit46）', variable=self.vcond, bg=C['bg'], fg=C['text'],
                       activebackground=C['bg'], activeforeground=C['text'],
                       selectcolor=C['field']).grid(row=6, column=0, columnspan=2, sticky='w', pady=4)
        self.preview = tk.Label(f, text='', bg=C['bg'], fg=C['muted'], justify='left',
                                wraplength=420, anchor='w')
        self.preview.grid(row=7, column=0, columnspan=2, sticky='w', pady=(6, 0))
        self.cb_src_style.bind('<<ComboboxSelected>>', lambda _e: self.refresh_positions('src'))
        self.cb_tgt_style.bind('<<ComboboxSelected>>', lambda _e: self.refresh_positions('tgt'))
        self.on_pick()

    def _style_id(self, which):
        var = self.vsrc if which == 'src' else self.vtgt
        return int(var.get().split(' ', 1)[0])

    def refresh_positions(self, which, keep=None):
        """按当前风格重建位置下拉；keep = 想要保持的位置组（改记录时用）。"""
        style_id = self._style_id(which)
        choices = list(store.position_choices(style_id))
        if keep is not None and frozenset(keep) not in [g for g, _l in choices]:
            import coach_link_edit as cle
            label = ('、'.join(cle.POS[p] for p in sorted(keep)) + '（当前，超出允许）'
                     if keep else '不限（当前）')
            choices.append((frozenset(keep), label))
        labels = [label for _g, label in choices]
        combo = self.cb_srcpos if which == 'src' else self.cb_tgtpos
        var = self.vsrcpos if which == 'src' else self.vtgtpos
        combo['values'] = labels
        if which == 'src':
            self._src_choices = choices
        else:
            self._tgt_choices = choices
        if keep is not None:
            for group, label in choices:
                if frozenset(group) == frozenset(keep):
                    var.set(label)
                    return
        var.set(labels[0] if labels else '不限')

    def _picked_positions(self, which):
        var = self.vsrcpos if which == 'src' else self.vtgtpos
        choices = self._src_choices if which == 'src' else self._tgt_choices
        for group, label in choices:
            if label == var.get():
                return set(group)
        return set()

    def current_id(self):
        sel = self.listbox.curselection()
        if sel:
            self.selected_id = self.ids[sel[0]]
        return getattr(self, 'selected_id', None)

    @staticmethod
    def _style_name(style_id, names):
        for name in names:
            if name.split(' ', 1)[0] == str(style_id):
                return name
        return names[0] if names else ''

    def on_pick(self):
        lid = self.current_id()
        if lid is None:
            return
        info = self.links[lid]
        self.vsrc.set(self._style_name(info['src_style'], self.style_names))
        self.vtgt.set(self._style_name(info['tgt_style'], self.style_names))
        self.refresh_positions('src', keep=info['src_pos'])
        self.refresh_positions('tgt', keep=info['tgt_pos'])
        self.vcond.set(bool(info.get('condition')))
        self.preview.configure(text='当前：%s\n改完点「确定」写 cpk（会重放组件并同步登记）。'
                               % store.link_summary(info))

    def apply(self):
        lid = self.current_id()
        if lid is None:
            raise RuntimeError('先选一条联动')
        self.result = store.update_link(lid, self._style_id('src'), self._picked_positions('src'),
                                        self._style_id('tgt'), self._picked_positions('tgt'),
                                        self.vcond.get())


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('ef27 教练修改器')
        self.geometry('1120x720')
        self._family = _ui_theme(self)

        self.coaches = []
        self.current = None
        self.links = {}
        self.boosters = {}
        self.extra_boosters = {}
        self._texts_b = []
        self._texts_l = []
        self._photo = None

        self._build()
        self.refresh_all()

    # ------------------------------------------------ 界面
    def _build(self):
        head = tk.Frame(self, bg=C['bg'], padx=14, pady=10)
        head.pack(fill='x')
        tk.Label(head, text='教练修改器', bg=C['bg'], fg='#e5c88d',
                 font=(self._family, 15, 'bold')).pack(side='left')
        self.only_managed = tk.BooleanVar(value=True)
        tk.Checkbutton(head, text='只改我自己加的', variable=self.only_managed,
                       bg=C['bg'], fg=C['muted'], selectcolor=C['field'],
                       activebackground=C['bg'], activeforeground=C['text']).pack(side='left', padx=14)
        self.status = tk.StringVar(value='就绪')
        tk.Label(head, textvariable=self.status, bg=C['bg'], fg=C['muted']).pack(side='left', padx=14)
        ttk.Button(head, text='刷新', command=self.refresh_all).pack(side='right')

        body = tk.Frame(self, bg=C['bg'], padx=14, pady=4)
        body.pack(fill='both', expand=True)

        left = tk.Frame(body, bg=C['panel'], padx=10, pady=10)
        left.pack(side='left', fill='y')
        tk.Label(left, text='教练', bg=C['panel'], fg=C['muted']).pack(anchor='w')
        self.search = tk.StringVar()
        entry = ttk.Entry(left, textvariable=self.search, width=28)
        entry.pack(fill='x', pady=6)
        entry.bind('<KeyRelease>', lambda _e: self.fill_list())
        self.tree = ttk.Treeview(left, columns=('name',), show='headings', height=24)
        self.tree.heading('name', text='名字（id）')
        self.tree.column('name', width=250)
        self.tree.pack(fill='both', expand=True)
        self.tree.bind('<<TreeviewSelect>>', lambda _e: self.on_select())

        right = tk.Frame(body, bg=C['bg'])
        right.pack(side='left', fill='both', expand=True, padx=(12, 0))

        panel = tk.Frame(right, bg=C['panel'], padx=12, pady=10)
        panel.pack(fill='x')
        self.portrait = tk.Label(panel, text='头像\n—', bg=C['panel'], fg=C['muted'],
                                 width=16, height=8)
        self.portrait.pack(side='left')
        meta = tk.Frame(panel, bg=C['panel'])
        meta.pack(side='left', fill='both', expand=True, padx=12)
        self.meta_title = tk.Label(meta, text='（未选教练）', bg=C['panel'], fg=C['text'],
                                   font=(self._family, 13, 'bold'), anchor='w')
        self.meta_title.pack(fill='x')
        self.meta_sub = tk.Label(meta, text='', bg=C['panel'], fg=C['muted'], anchor='w', justify='left')
        self.meta_sub.pack(fill='x', pady=(4, 0))

        nb = ttk.Notebook(right)
        nb.pack(fill='both', expand=True, pady=(10, 0))
        tab_t = tk.Frame(nb, bg=C['bg'], padx=12, pady=12)
        tab_b = tk.Frame(nb, bg=C['bg'], padx=12, pady=12)
        tab_l = tk.Frame(nb, bg=C['bg'], padx=12, pady=12)
        # 战术放第一个页签（index 0）
        nb.add(tab_t, text='战术')
        nb.add(tab_b, text='增能')
        nb.add(tab_l, text='联动')
        self._build_tactics(tab_t)
        self._build_booster(tab_b)
        self._build_link(tab_l)
        nb.select(tab_t)
        # 下拉框一换就刷描述区（原来只在切换教练时刷，手动换项不更新）
        for combo in (self.cb_b1, self.cb_b2, self.cb_l1, self.cb_l2):
            combo.bind('<<ComboboxSelected>>', lambda _e: self.render_info())
            combo.bind('<Return>', lambda _e: self.render_info())

    def _slot_row(self, parent, row, label):
        tk.Label(parent, text=label, bg=C['bg'], fg=C['muted'], width=7, anchor='w').grid(
            row=row, column=0, sticky='w', pady=(0, 6))
        var = tk.StringVar()
        combo = ttk.Combobox(parent, textvariable=var, state='readonly', width=70)
        combo.grid(row=row, column=1, sticky='we', pady=(0, 6))
        return var, combo

    def _build_booster(self, f):
        self.b1, self.cb_b1 = self._slot_row(f, 0, '增能 1')
        self.b2, self.cb_b2 = self._slot_row(f, 1, '增能 2')

        # 增能 3 槽：增能 1 不在附带表内时整行隐藏
        self.extra_slot_label = tk.Label(
            f, text='增能 3', bg=C['bg'], fg=C['muted'], width=7, anchor='w')
        self.extra_slot_label.grid(
            row=2, column=0, sticky='w', pady=(0, 6))
        self.extra_row = tk.Frame(f, bg=C['bg'])
        self.extra_row.grid(row=2, column=1, sticky='w', pady=(0, 6))
        self.extra_attr = tk.StringVar(value='—')
        self.extra_amount = tk.StringVar(value='—')
        # 先数值，再字段：例如 2 → 加速（信息板显示 +2 加速）
        self.sp_extra_amount = ttk.Spinbox(
            self.extra_row, from_=1, to=20, textvariable=self.extra_amount, width=4,
            state='normal')
        self.sp_extra_amount.pack(side='left')
        self.cb_extra_attr = ttk.Combobox(
            self.extra_row, textvariable=self.extra_attr, values=list(extra_boosters.ATTRIBUTES),
            state='readonly', width=16)
        self.cb_extra_attr.pack(side='left', padx=(6, 0))

        # 对齐的信息板：每个槽位固定三列（槽名 / 当前值 / 备注）
        self.booster_info = tk.Frame(f, bg=C['panel'], padx=10, pady=8)
        self.booster_info.grid(row=3, column=0, columnspan=2, sticky='we', pady=8)
        self.booster_info.columnconfigure(1, weight=1)
        self._booster_info_rows = []
        for info_row in range(3):
            name = tk.Label(self.booster_info, text='', bg=C['panel'], fg=C['muted'],
                            anchor='w', width=9)
            value = tk.Label(self.booster_info, text='', bg=C['panel'], fg=C['text'], anchor='w')
            note = tk.Label(self.booster_info, text='', bg=C['panel'], fg=C['warn'], anchor='e')
            name.grid(row=info_row, column=0, sticky='w', pady=1)
            value.grid(row=info_row, column=1, sticky='w', padx=(8, 0), pady=1)
            note.grid(row=info_row, column=2, sticky='e', padx=(8, 0), pady=1)
            self._booster_info_rows.append((name, value, note))
        self.extra_slot_label.grid_remove()
        self.extra_row.grid_remove()
        for widget in self._booster_info_rows[2]:
            widget.grid_remove()

        lo, hi = store.booster_range()
        row = tk.Frame(f, bg=C['bg'])
        row.grid(row=4, column=0, columnspan=2, sticky='w', pady=(0, 8))
        tk.Label(row, text='新增编号区间', bg=C['bg'], fg=C['muted']).pack(side='left')
        self.vlo = tk.IntVar(value=lo)
        self.vhi = tk.IntVar(value=hi)
        self.sb_b_lo = ttk.Spinbox(row, from_=1, to=1023, textvariable=self.vlo, width=7,
                                   state='disabled')
        self.sb_b_lo.pack(side='left', padx=(8, 2))
        tk.Label(row, text='–', bg=C['bg'], fg=C['muted']).pack(side='left')
        self.sb_b_hi = ttk.Spinbox(row, from_=1, to=1023, textvariable=self.vhi, width=7,
                                   state='disabled')
        self.sb_b_hi.pack(side='left', padx=(2, 6))
        self.unlock_b = tk.BooleanVar(value=False)
        self.chk_b_unlock = tk.Checkbutton(row, text='解锁', variable=self.unlock_b,
                                           command=self.toggle_booster_range, bg=C['bg'],
                                           fg=C['muted'], selectcolor=C['field'],
                                           activebackground=C['bg'], activeforeground=C['text'])
        self.chk_b_unlock.pack(side='left')
        ToolTip(self.chk_b_unlock, '默认锁定，避免误改新增编号区间；勾选后才能编辑并保存。')
        self.btn_b_range = ttk.Button(row, text='保存区间', command=self.apply_booster_range,
                                      state='disabled')
        self.btn_b_range.pack(side='left', padx=(6, 0))
        self.range_hint = tk.Label(row, text='', bg=C['bg'], fg=C['border'])
        self.range_hint.pack(side='left', padx=8)

        bar = tk.Frame(f, bg=C['bg'])
        bar.grid(row=5, column=0, columnspan=2, sticky='w')
        ttk.Button(bar, text='新建增能…', command=self.new_booster).pack(side='left')
        ttk.Button(bar, text='修改增能…', command=self.modify_booster).pack(side='left', padx=8)
        ttk.Button(bar, text='保存到存档', style='Accent.TButton',
                   command=self.save_boosters).pack(side='right')
        f.columnconfigure(1, weight=1)
        self.refresh_range_hint()

    def refresh_range_hint(self):
        try:
            lo, hi = store.load_settings()['booster_range']
            free = len(store.free_booster_ids(self.boosters, lo, hi))
            self.vlo.set(lo)
            self.vhi.set(hi)
            self.range_hint.configure(text='区间内空号 %d 个' % free)
        except Exception:
            pass

    def _desc_box(self, parent, row, height=5):
        box = tk.Text(parent, height=height, bg=C['panel'], fg=C['muted'], relief='flat',
                      wrap='word', padx=10, pady=8, highlightthickness=0,
                      insertwidth=0, cursor='arrow')
        box.grid(row=row, column=0, columnspan=2, sticky='we', pady=(0, 6))
        box.bind('<Key>', lambda e: 'break')      # 只读
        return box

    def _build_link(self, f):
        self.l1, self.cb_l1 = self._slot_row(f, 0, 'Link 1')
        self.link_info1 = self._desc_box(f, 1)
        ttk.Separator(f, orient='horizontal').grid(row=2, column=0, columnspan=2,
                                                   sticky='we', pady=(2, 10))
        self.l2, self.cb_l2 = self._slot_row(f, 3, 'Link 2')
        self.link_info2 = self._desc_box(f, 4)

        lo, hi = store.link_range()
        row = tk.Frame(f, bg=C['bg'])
        row.grid(row=5, column=0, columnspan=2, sticky='w', pady=(6, 8))
        tk.Label(row, text='新增编号区间', bg=C['bg'], fg=C['muted']).pack(side='left')
        self.vllo = tk.IntVar(value=lo)
        self.vlhi = tk.IntVar(value=hi)
        self.sb_l_lo = ttk.Spinbox(row, from_=1, to=1023, textvariable=self.vllo, width=7,
                                   state='disabled')
        self.sb_l_lo.pack(side='left', padx=(8, 2))
        tk.Label(row, text='–', bg=C['bg'], fg=C['muted']).pack(side='left')
        self.sb_l_hi = ttk.Spinbox(row, from_=1, to=1023, textvariable=self.vlhi, width=7,
                                   state='disabled')
        self.sb_l_hi.pack(side='left', padx=(2, 6))
        self.unlock_l = tk.BooleanVar(value=False)
        self.chk_l_unlock = tk.Checkbutton(row, text='解锁', variable=self.unlock_l,
                                           command=self.toggle_link_range, bg=C['bg'],
                                           fg=C['muted'], selectcolor=C['field'],
                                           activebackground=C['bg'], activeforeground=C['text'])
        self.chk_l_unlock.pack(side='left')
        ToolTip(self.chk_l_unlock, '默认锁定，避免误改新增编号区间；勾选后才能编辑并保存。')
        self.btn_l_range = ttk.Button(row, text='保存区间', command=self.apply_link_range,
                                      state='disabled')
        self.btn_l_range.pack(side='left', padx=(6, 0))
        self.link_range_hint = tk.Label(row, text='', bg=C['bg'], fg=C['border'])
        self.link_range_hint.pack(side='left', padx=8)

        bar = tk.Frame(f, bg=C['bg'])
        bar.grid(row=6, column=0, columnspan=2, sticky='w')
        ttk.Button(bar, text='新建联动…', command=self.new_link).pack(side='left')
        ttk.Button(bar, text='修改联动…', command=self.modify_link).pack(side='left', padx=8)
        ttk.Button(bar, text='保存到存档', style='Accent.TButton',
                   command=self.save_links).pack(side='right')
        f.columnconfigure(1, weight=1)
        self.refresh_link_range_hint()

    def _build_tactics(self, f):
        self.tactic_vars = {}
        for row, (field, label) in enumerate(store.TACTICS):
            tk.Label(f, text=label, bg=C['bg'], fg=C['muted'], width=20,
                     anchor='w').grid(row=row, column=0, sticky='w', pady=4)
            var = tk.IntVar(value=0)
            ttk.Spinbox(f, from_=0, to=99, textvariable=var, width=8).grid(
                row=row, column=1, sticky='w', pady=4)
            self.tactic_vars[field] = var
        ttk.Button(f, text='保存战术', style='Accent.TButton', command=self.save_tactics).grid(
            row=len(store.TACTICS), column=0, sticky='w', pady=16)

    # ------------------------------------------------ 数据
    def refresh_all(self):
        try:
            store.clear_cache()
            self.coaches = store.coaches()
            self.links = store.links()
            self.boosters = store.boosters()
            self.extra_boosters = extra_boosters.read(store.ROOT)
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror('读取失败', str(exc), parent=self)
            return
        self._texts_b = [store.booster_choice_text(d)
                         for d in sorted(self.boosters.values(), key=lambda d: d['id'])]
        self._texts_l = [store.link_choice_text(d)
                         for d in sorted(self.links.values(), key=lambda d: d['id'])]
        protected = set(self.extra_boosters)
        choices = [text for bid, text in zip(self.booster_ids(), self._texts_b)
                   if bid not in protected]
        for cb in (self.cb_b1, self.cb_b2):
            cb['values'] = choices
        for cb in (self.cb_l1, self.cb_l2):
            cb['values'] = self._texts_l
        self.fill_list()
        self.refresh_range_hint()
        self.refresh_link_range_hint()
        info = ''
        try:
            import portrait
            s = portrait.summary()
            info = ' · 头像 %d 张（cue）' % s['cue'] if s.get('cue') else ''
        except Exception:
            pass
        self.status.set('教练 %d 位 · 联动 %d · 增能 %d%s%s' % (
            len(self.coaches), len(self.links), len(self.boosters), info,
            ' · ⚠ 游戏在运行' if store.game_running() else ''))
        if self.current:
            self.select_current()

    def fill_list(self):
        self.tree.delete(*self.tree.get_children())
        needle = self.search.get().strip().lower()
        for i, c in enumerate(self.coaches):
            tail = (str(c['coach_id']) if c['serial'] == c['coach_id']
                    else '%s:%s' % (c['coach_id'], c['serial']))
            label = '%s（%s）' % (c['name'], tail)
            if needle and needle not in label.lower():
                continue
            self.tree.insert('', 'end', iid=str(i), values=(label,))
        self.select_current()

    def select_current(self):
        if not self.current:
            return
        for iid in self.tree.get_children():
            if self.coaches[int(iid)]['key'] == self.current['key']:
                self.tree.selection_set(iid)
                self.tree.see(iid)
                return

    def on_select(self):
        sel = self.tree.selection()
        if not sel:
            return
        self.current = self.coaches[int(sel[0])]
        ids = self.current['ability_id']
        self._set_combo(self.b1, self.booster_ids(), ids[0] if len(ids) > 0 else 0, self.cb_b1, self._texts_b)
        self._set_combo(self.b2, self.booster_ids(), ids[1] if len(ids) > 1 else 0, self.cb_b2, self._texts_b)
        self._set_combo(self.l1, self.link_ids(), ids[2] if len(ids) > 2 else 0, self.cb_l1, self._texts_l)
        self._set_combo(self.l2, self.link_ids(), ids[3] if len(ids) > 3 else 0, self.cb_l2, self._texts_l)
        locked = bool(ids) and ids[0] in self.extra_boosters
        self.cb_b1.configure(state='disabled' if locked else 'readonly',
                             style='Locked.TCombobox' if locked else 'TCombobox')
        self.cb_b2.configure(state='readonly', style='TCombobox')
        for field, _label in store.TACTICS:
            self.tactic_vars[field].set(int(self.current['tactics'].get(field) or 0))
        self.render_info()
        self.render_portrait()

    def booster_ids(self):
        return [d['id'] for d in sorted(self.boosters.values(), key=lambda d: d['id'])]

    def link_ids(self):
        return [d['id'] for d in sorted(self.links.values(), key=lambda d: d['id'])]

    def _set_combo(self, var, ids, value, combo, texts):
        if value in ids:
            var.set(texts[ids.index(value)])
        else:
            var.set('（缺失）编号 %s' % value)

    def _combo_id(self, var, ids, texts):
        try:
            return ids[texts.index(var.get())]
        except ValueError:
            return None

    def _missing(self, var, ids, texts):
        return self._combo_id(var, ids, texts) is None and var.get()

    def render_info(self):
        b_ids, l_ids = self.booster_ids(), self.link_ids()
        b1_id = self._combo_id(self.b1, b_ids, self._texts_b)
        b2_id = self._combo_id(self.b2, b_ids, self._texts_b)
        b1_text = store.booster_summary(self.boosters[b1_id]) if b1_id in self.boosters else '未选'
        b2_text = store.booster_summary(self.boosters[b2_id]) if b2_id in self.boosters else '未选'
        extra_rows = self.extra_boosters.get(b1_id) or []
        info = (
            ('增能 1', b1_text, '自带增能 3 · 已锁定' if extra_rows else ''),
            ('增能 2', b2_text, ''),
            ('增能 3', extra_boosters.describe(extra_rows) if extra_rows else '—',
             ('来源：增能 1 的 %s' % b1_id) if extra_rows else ''),
        )
        for row, (name_text, value_text, note_text) in zip(self._booster_info_rows, info):
            name_lbl, value_lbl, note_lbl = row
            name_lbl.configure(text=name_text, fg=C['warn'] if note_text.startswith('自带') else C['muted'])
            value_lbl.configure(text=value_text)
            note_lbl.configure(text=note_text)
        if extra_rows:
            self.extra_slot_label.grid()
            self.extra_row.grid()
            for widget in self._booster_info_rows[2]:
                widget.grid()
            attr_index, amount = extra_rows[0]
            self.extra_attr.set(extra_boosters.ATTRIBUTES[attr_index])
            self.extra_amount.set(str(amount))
            self.cb_extra_attr.configure(state='readonly', style='TCombobox')
            self.sp_extra_amount.configure(state='normal', style='TSpinbox')
        else:
            self.extra_slot_label.grid_remove()
            self.extra_row.grid_remove()
            for widget in self._booster_info_rows[2]:
                widget.grid_remove()
            self.extra_attr.set('—')
            self.extra_amount.set('—')
            self.cb_extra_attr.configure(state='disabled', style='Locked.TCombobox')
            self.sp_extra_amount.configure(state='disabled', style='Locked.TSpinbox')

        for box, var in ((self.link_info1, self.l1), (self.link_info2, self.l2)):
            box.configure(state='normal')
            box.delete('1.0', 'end')
            lid = self._combo_id(var, l_ids, self._texts_l)
            if lid in self.links:
                box.insert('end', store.link_text(self.links[lid]))
            else:
                box.insert('end', '未选')
            box.configure(state='disabled')

    def render_portrait(self):
        c = self.current
        if not c:
            return
        self.meta_title.configure(text='%s（%s）' % (c['name'], c['coach_id']))
        ids = c['ability_id']
        sub = '能力槽：%s / %s / %s / %s\n战术：%s' % (
            ids[0] if len(ids) > 0 else '-', ids[1] if len(ids) > 1 else '-',
            ids[2] if len(ids) > 2 else '-', ids[3] if len(ids) > 3 else '-',
            ' · '.join('%s %s' % (label, c['tactics'].get(field)) for field, label in store.TACTICS))
        self.meta_sub.configure(text=sub)
        png = None
        try:
            import portrait
            png = portrait.png_for(c['coach_id'])
        except Exception:
            png = None
        if not png:
            self.portrait.configure(image='', text='头像\n（无贴图/加密包）',
                                    width=16, height=6)
            self.portrait.image = None
            return
        try:
            from PIL import Image, ImageTk
            img = Image.open(png).convert('RGBA').resize((160, 160), Image.LANCZOS)
            self._photo = ImageTk.PhotoImage(img)
            self.portrait.configure(image=self._photo, text='', width=160, height=160)
            return
        except Exception:
            pass
        # 没有 PIL（例如用 -S 启动）时退回 Tk 自带 PNG 解码
        try:
            ph = tk.PhotoImage(file=png)
            factor = max(1, round(ph.width() / 160))
            if factor > 1:
                ph = ph.subsample(factor)
            self._photo = ph
            self.portrait.configure(image=ph, text='', width=ph.width(), height=ph.height())
        except Exception:
            self.portrait.configure(image='', text='头像\n解码失败', width=16, height=6)

    # ------------------------------------------------ 动作
    def _need_coach(self):
        if not self.current:
            raise RuntimeError('先在左边选一位教练')
        return self.current

    def _save_slots(self, slots, ids, texts, label):
        c = self._need_coach()
        current_ids = c.get('ability_id') or []
        changes = {}
        changed_names = []
        for slot, var, slot_name in slots:
            value = self._combo_id(var, ids, texts)
            if value is None:
                continue
            previous = int(current_ids[slot]) if slot < len(current_ids) else 0
            if value != previous:
                changes[slot] = value
                changed_names.append('%s=%s' % (slot_name, value))
        if not changes:
            self.status.set('没有需要覆盖的%s槽位，存档未修改' % label)
            return
        _doc, backup = store.set_slots(c['key'], changes)
        self.status.set('已保存 %s 的%s：%s（备份 %s）' % (
            c['name'], label, ' / '.join(changed_names), os.path.basename(backup)))

    def save_boosters(self):
        try:
            c = self._need_coach()
            current_ids = c.get('ability_id') or []
            ids = self.booster_ids()
            changes = {}
            changed_names = []
            for slot, var, slot_name in ((0, self.b1, '增能 1'), (1, self.b2, '增能 2')):
                value = self._combo_id(var, ids, self._texts_b)
                if value is None:
                    continue
                previous = int(current_ids[slot]) if slot < len(current_ids) else 0
                if value != previous:
                    changes[slot] = value
                    changed_names.append('%s=%s' % (slot_name, value))

            first_id = int(current_ids[0]) if current_ids else 0
            extra_rows = self.extra_boosters.get(first_id) or []
            extra_change = None
            if extra_rows:
                attr_name = self.extra_attr.get()
                if attr_name not in extra_boosters.ATTRIBUTES:
                    raise RuntimeError('请选择增能 3 的字段')
                attr_index = extra_boosters.ATTRIBUTES.index(attr_name)
                try:
                    amount = int(str(self.extra_amount.get()).strip())
                except ValueError:
                    raise RuntimeError('增能 3 的数值必须是 1~20 的整数')
                if not 1 <= amount <= 20:
                    raise RuntimeError('增能 3 的数值必须是 1~20')
                old_attr, old_amount = extra_rows[0]
                if (attr_index, amount) != (old_attr, old_amount):
                    extra_change = (attr_index, amount)

            if not changes and extra_change is None:
                self.status.set('没有需要保存的更改，存档未修改')
                return
            if store.game_running():
                raise RuntimeError('保存前先完全退出游戏和网关')

            parts = []
            backups = []
            if changes:
                _doc, backup = store.set_slots(c['key'], changes)
                parts.append('增能槽：%s' % ' / '.join(changed_names))
                backups.append(os.path.basename(backup))
            if extra_change is not None:
                attr_index, amount = extra_change
                backup = extra_boosters.update(store.ROOT, first_id, attr_index, amount,
                                                backup_dir=store.BACKUP_DIR)
                parts.append('增能 3：%+d %s' % (amount, extra_boosters.ATTRIBUTES[attr_index]))
                backups.append(os.path.basename(backup or ''))
            self.status.set('已保存 %s 的%s（备份 %s）' % (
                c['name'], '；'.join(parts), ' / '.join(backups)))
            self.refresh_all()
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror('保存失败', str(exc), parent=self)

    def save_links(self):
        try:
            self._save_slots(((2, self.l1, 'Link 1'), (3, self.l2, 'Link 2')),
                             self.link_ids(), self._texts_l, '联动')
            self.refresh_all()
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror('保存失败', str(exc), parent=self)

    def save_tactics(self):
        try:
            c = self._need_coach()
            changes = {f: int(v.get()) for f, v in self.tactic_vars.items()}
            _doc, backup = store.set_tactics(c['key'], changes)
            self.status.set('已保存 %s 的战术（备份 %s）' % (c['name'], os.path.basename(backup)))
            self.refresh_all()
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror('保存失败', str(exc), parent=self)

    def toggle_booster_range(self):
        state = 'normal' if self.unlock_b.get() else 'disabled'
        for widget in (self.sb_b_lo, self.sb_b_hi, self.btn_b_range):
            widget.configure(state=state)

    def toggle_link_range(self):
        state = 'normal' if self.unlock_l.get() else 'disabled'
        for widget in (self.sb_l_lo, self.sb_l_hi, self.btn_l_range):
            widget.configure(state=state)

    def apply_booster_range(self):
        try:
            lo, hi = int(self.vlo.get()), int(self.vhi.get())
            store.set_booster_range(lo, hi)
            self.refresh_range_hint()
            self.status.set('新增增能编号区间已设为 %d~%d' % (lo, hi))
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror('设置失败', str(exc), parent=self)

    def refresh_link_range_hint(self):
        try:
            lo, hi = store.link_range()
            free = len(store.free_link_ids(self.links))
            self.vllo.set(lo)
            self.vlhi.set(hi)
            self.link_range_hint.configure(text='区间内空号 %d 个' % free)
        except Exception:
            pass

    def apply_link_range(self):
        try:
            lo, hi = int(self.vllo.get()), int(self.vlhi.get())
            store.set_link_range(lo, hi)
            self.refresh_link_range_hint()
            self.status.set('新增联动编号区间已设为 %d~%d' % (lo, hi))
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror('设置失败', str(exc), parent=self)

    def modify_link(self):
        try:
            if store.game_running():
                raise RuntimeError('修改联动要改 cpk，先完全退出游戏和网关')
            items = self.links
            if self.only_managed.get():
                owned = store.managed_ids('link')
                items = {k: v for k, v in self.links.items() if k in owned}
            if not items:
                raise RuntimeError('没有你自己新增/改过的联动；要改原生条目请取消勾选「只改我自己加的」')
            dlg = ModifyLink(self, items)
            self.wait_window(dlg)
            if dlg.result:
                self.status.set('已修改联动 %d：%s' % (dlg.result.get('id', 0),
                                                     dlg.result['summary']))
                self.refresh_all()
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror('修改失败', str(exc), parent=self)

    def modify_booster(self):
        try:
            if store.game_running():
                raise RuntimeError('修改增能要改 cpk，先完全退出游戏和网关')
            items = self.boosters
            if self.only_managed.get():
                owned = store.managed_ids('booster')
                items = {k: v for k, v in self.boosters.items() if k in owned}
            items = {k: v for k, v in items.items() if k not in self.extra_boosters}
            if not items:
                raise RuntimeError('没有你自己新增/改过的增能；要改原生条目请取消勾选「只改我自己加的」')
            dlg = ModifyBooster(self, items)
            self.wait_window(dlg)
            if dlg.result:
                self.status.set('已修改增能 %s（组件 %s）' % (
                    dlg.result['summary'], os.path.basename(dlg.result['component'])))
                self.refresh_all()
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror('修改失败', str(exc), parent=self)

    def new_booster(self):
        try:
            if store.game_running():
                raise RuntimeError('新增增能要改 cpk，先完全退出游戏和网关')
            dlg = NewBooster(self, set(self.boosters))
            self.wait_window(dlg)
            if dlg.result:
                self.status.set('已新建增能 %s（组件 %s）' % (
                    dlg.result['summary'], os.path.basename(dlg.result['component'])))
                self.refresh_all()
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror('新建失败', str(exc), parent=self)

    def new_link(self):
        try:
            if store.game_running():
                raise RuntimeError('新建联动要改 cpk，先完全退出游戏和网关')
            dlg = NewLink(self, set(self.links))
            self.wait_window(dlg)
            if dlg.result:
                self.status.set('已新建联动 %s（组件 %s）' % (
                    dlg.result['summary'], os.path.basename(dlg.result['component'])))
                self.refresh_all()
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror('新建失败', str(exc), parent=self)


def selftest():
    store.clear_cache()
    coaches = store.coaches()
    links = store.links()
    boost = store.boosters()
    print('coaches', len(coaches), 'links', len(links), 'boosters', len(boost))
    lid = min(links)
    print(store.link_text(links[lid]))
    print('tactics rows', store.tactics_rows())
    try:
        import portrait
        print('portrait index', portrait.summary())
        print('portrait png', portrait.png_for(coaches[0]['coach_id']))
    except Exception as exc:  # noqa: BLE001
        print('portrait error', exc)


def main():
    if '--version' in sys.argv:
        print('ef27 教练修改器 v%s' % VERSION)
        return
    if '--selftest' in sys.argv:
        selftest()
        return
    if '--smoke' in sys.argv:
        app = App()
        app.after(500, app.destroy)
        app.mainloop()
        print('smoke ok')
        return
    try:
        App().mainloop()
    except Exception:  # noqa: BLE001
        import traceback
        detail = traceback.format_exc()
        try:
            root = tk.Tk()
            root.withdraw()
            messagebox.showerror('教练修改器启动失败', detail)
            root.destroy()
        except Exception:
            print(detail)
        raise


if __name__ == '__main__':
    main()
