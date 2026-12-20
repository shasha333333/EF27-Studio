# -*- coding: utf-8 -*-
"""改版侧栏：搜索 / 筛选 / 球员列表（接回原有 cards 后端）。

保留 panels.py 依赖的全部属性名：search / type_box / pos_box / tree / count /
only_dirty / only_broken / ovr_min_var / ovr_max_var / scope_var / sort_var / rep_var。
"""
import tkinter as tk
from tkinter import ttk

from core.common import SEARCH_HINT
from ui.layout import (ACCENT, BORDER, C, FG, HoverTip, LEFT_WIDTH, MUTED,
                       PANEL, PANEL2, ZebraTree, _rep_icons)
from core.cards import REPLACE_BLOCKED, REPLACE_CHOICES, REPLACE_NO_INDEX, REPLACE_OK


def build_left(app, host, scale):
    left = ttk.Frame(host, padding=(12, 6, 12, 10))
    left.pack(fill='both', expand=True)

    # 搜索
    app.search = tk.Entry(left, bg=PANEL2, fg=MUTED, insertbackground=FG, relief='flat',
                           highlightthickness=1, highlightbackground=BORDER,
                           highlightcolor=ACCENT, font=('Microsoft YaHei UI', 10))
    app.search.pack(fill='x', pady=(0, 8), ipady=6)
    app.search.insert(0, SEARCH_HINT)
    app.search.bind('<FocusIn>', app._search_focus_in)
    app.search.bind('<FocusOut>', app._search_focus_out)
    app.search.bind('<KeyRelease>', lambda e: app._fill_tree(app._search_text()))
    app.search_clear = tk.Label(left, text='×', bg=PANEL2, fg=MUTED, cursor='hand2',
                                font=('Microsoft YaHei UI', 12))
    app.search_clear.place(in_=app.search, relx=1.0, x=-8, rely=0.5, anchor='e')
    app.search_clear.bind('<Button-1>', lambda e: app._clear_search())
    app.root.bind('<Control-f>', app._focus_search)

    def refill(_event=None):
        app._fill_tree(app._search_text())

    filt = ttk.Frame(left)
    filt.pack(fill='x', pady=(0, 6))
    filt.columnconfigure(0, weight=1)
    filt.columnconfigure(1, weight=1)

    app.type_var = tk.StringVar(value='全部')
    app.type_box = ttk.Combobox(filt, textvariable=app.type_var, state='readonly', values=['全部'])
    app.type_box.grid(row=0, column=0, sticky='ew', padx=(0, 4))
    app.type_box.bind('<<ComboboxSelected>>', refill)
    app.pos_var = tk.StringVar(value='全部')
    app.pos_box = ttk.Combobox(filt, textvariable=app.pos_var, state='readonly', values=['全部'])
    app.pos_box.grid(row=0, column=1, sticky='ew', padx=(4, 0))
    app.pos_box.bind('<<ComboboxSelected>>', refill)

    extra = ttk.Frame(left)
    extra.pack(fill='x', pady=(0, 8))
    app.only_dirty = tk.BooleanVar(value=False)
    app.only_dirty_chk = ttk.Checkbutton(extra, text='已修改', variable=app.only_dirty,
                                         command=refill)
    app.only_dirty_chk.pack(side='left')
    app.only_broken = tk.BooleanVar(value=False)
    ttk.Checkbutton(extra, text='仅异常', variable=app.only_broken, command=refill).pack(side='left', padx=(10, 0))
    app.ovr_min_var = tk.IntVar(value=0)
    app.ovr_max_var = tk.IntVar(value=180)
    ovr = ttk.Frame(extra)
    ovr.pack(side='right')
    ttk.Label(ovr, text='OVR', style='Muted.TLabel').pack(side='left', padx=(0, 4))
    for var, ph in ((app.ovr_min_var, '0'), (app.ovr_max_var, '180')):
        sp = ttk.Spinbox(ovr, from_=0, to=180, width=4, justify='center',
                         textvariable=var, command=refill)
        sp.pack(side='left')
        sp.bind('<KeyRelease>', lambda e: refill())
        sp.bind('<FocusOut>', lambda e: refill())
        if var is app.ovr_min_var:
            ttk.Label(ovr, text='–', style='Muted.TLabel').pack(side='left', padx=2)

    # 计数（保留原有 count 属性，_fill_tree 会改写）
    app.count = ttk.Label(left, text='', style='Muted.TLabel', justify='left',
                          wraplength=int(LEFT_WIDTH * scale) - 32)
    app.count.pack(side='top', anchor='w', pady=(0, 4))

    # 旧筛选兼容属性（不显示）
    app.sort_var = tk.StringVar(value='OVR')
    app.scope_var = tk.StringVar(value='全部')
    app.rep_var = tk.StringVar(value='全部')
    app.btn_all = app.btn_official = app.btn_custom = None

    wrap = ttk.Frame(left)
    wrap.pack(fill='both', expand=True)
    cols = ('ovr', 'name', 'id')
    app.tree = ZebraTree(wrap, columns=cols, show='tree headings', selectmode='browse')
    app.tree.tag_configure('zebra', background=C['zebra'])
    app._rep_icons = _rep_icons(app.root)
    app.tree.heading('#0', text='')
    app.tree.column('#0', width=int(26 * scale), minwidth=22, stretch=False, anchor='center')
    for col, text, width in (('ovr', 'OVR', 42), ('name', '名字', 132), ('id', '卡号', 108)):
        app.tree.heading(col, text=text)
        app.tree.column(col, width=int(width * scale), minwidth=34,
                        anchor='w' if col != 'ovr' else 'center', stretch=col == 'name')
    bar = ttk.Scrollbar(wrap, orient='vertical', command=app.tree.yview)
    app.tree.configure(yscrollcommand=bar.set)
    bar.pack(side='right', fill='y')
    app.tree.pack(side='left', fill='both', expand=True)
    app.tree.bind('<<TreeviewSelect>>', lambda e: app._on_select())
    app.tree_menu = tk.Menu(app.root, tearoff=0)
    app.tree_menu.add_command(label='复制卡号', command=app._copy_card_id)
    app.tree_menu.add_command(label='复制名字', command=app._copy_card_name)
    app.tree_menu.add_separator()
    app.tree_menu.add_command(label='只看已修改（未出包）', command=lambda: (
        app.only_dirty.set(not app.only_dirty.get()), app._fill_tree(app._search_text())))
    app.tree.bind('<Button-3>', app._tree_menu_popup)
    app._rep_tip = HoverTip(app.tree)
    app._slot_tip = HoverTip(app.root)

    def _hover(e):
        row = app.tree.identify_row(e.y)
        col = app.tree.identify_column(e.x)
        if row and col == '#0':
            app._rep_tip.show(app._replace_hint(app._card_of(row)), e.x_root + 16, e.y_root + 14)
        else:
            app._rep_tip.hide()

    app.tree.bind('<Motion>', _hover, add='+')
    app.tree.bind('<Leave>', lambda e: app._rep_tip.hide(), add='+')
    app.tree.bind('<Button-1>', lambda e: app._rep_tip.hide(), add='+')
