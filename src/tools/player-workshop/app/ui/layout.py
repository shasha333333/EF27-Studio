# -*- coding: utf-8 -*-
"""卡面重绘 · **界面（唯一创建控件的地方）**。

> 2026-11-30 从 `redraw_panels` / `redraw_slots` / `redraw_movie` 里抽出来，
> 目的：**改界面只看这一个文件**，逻辑（选卡、预览、出包、动效解析）留在各自的 mixin 里。
> `PanelsMixin._build_ui()` / `SlotsMixin._build_slot_rows()` / `MovieMixin._build_movie_row()`
> 现在只是转调这里的函数。

## 约定（改界面时守这几条）

1. 这里的函数只接收 `app`，**所有控件都挂到 `app.xxx`**（`app.tree` / `app.canvas` / `app.build_btn`…），
   因为逻辑层直接按属性名访问它们；名字别改。
2. **命令（command/bind）只指向 `app` 上已有的方法**（`app._pick` / `app._do_build` / `app._request`…），
   本文件不写业务逻辑。
3. 「建了但不 pack」= 界面上的隐藏项（v0.6.2 起用户要求把预览/渲染配置藏起来）。**保留不 pack，别删**，
   否则对应变量/回调会找不到控件。
4. 尺寸/文案改了不影响逻辑；但 `app.rows[name] = {...}` 那四个键（label/state/pick/clear）是
   `_refresh_slots()` 直接用的，删了会崩。
5. `ttk` 样式（`apply_style`）在这里统一定义，颜色在本文件的 `UI_COLORS`。
6. 左栏宽度固定（`LEFT_WIDTH`），内容再长也不许撑宽左栏。

## 界面骨架

```
root 1460×780（小屏自动收缩）
├─ left  「选择卡」：搜索框 / 排序 / 范围(官方|自制) / 卡种·位置 / 可替换+重置 / 卡表 / 计数
└─ right
   ├─ top     卡名(head) + 流程提示 + 状态(status) + 「隐藏动效块」勾选框
   ├─ bottom  【固定贴底，窗口再矮也不会被挤掉】操作栏 + log
   ├─ row     三个分组框：大图预览 | 列表小图（日期角标） | 横版（复位本卡摆放）
   ├─ lower   左：槽位表(小图·人物·底纹 + 折叠 f09)　右：动效影片块（可整体隐藏，见 ui-config.json）
   └─ (隐藏)  小图背景 / 半张羽化 / 横版倍率 / 动态背景 / 动效层 / 模式 / 流光 / 关静态底
```

对话框（影片库选片、确认框）还在 `redraw_movie.py` / 各 mixin 里，不在本文件。
"""
import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

from core import common as redraw_common
from core.common import (
    CUSTOM_SCOPE_ENABLED,
    MONTHS,
    SCOPES,
    SEARCH_HINT,
    TYPE_ORDER,
    VERSION,
)

from cardrender import anim_preview
from cardrender import layers
from cardrender import preview
from cardrender import render
from core.cards import (REPLACE_BLOCKED, REPLACE_CHOICES, REPLACE_NO_INDEX,
                          REPLACE_OK)   # 「可替换」状态：列图标 + 悬浮说明 + 筛选项

UI_COLORS = {
    "bg": "#11151c", "panel": "#181e28", "field": "#222b39", "hover": "#2b3647",
    "border": "#2e394b", "text": "#e6ebf2", "muted": "#8f9db3", "zebra": "#1c2330",
    "accent": "#35c77a", "accent_hi": "#52d891", "accent_fg": "#06180e",
    "select": "#23704d", "warn": "#f0b14a", "danger": "#f27474",
}
C = UI_COLORS
BG, PANEL, PANEL2 = C['bg'], C['panel'], C['field']
FG, MUTED, BORDER = C['text'], C['muted'], C['border']
ACCENT, WARN = C['accent'], C['warn']

LEFT_WIDTH = 344   # 左栏固定宽度（96 DPI 下的像素，随系统缩放放大）


FONT = 'Microsoft YaHei UI'


def apply_style(root):
    """ttk 主题与配色（clam + 深色）。改配色只动 `UI_COLORS`。"""
    style = ttk.Style(root)
    try:
        style.theme_use('clam')
    except tk.TclError:
        pass
    border, hover = BORDER, C['hover']
    accent_hover, accent_fg, select = C['accent_hi'], C['accent_fg'], C['select']
    flat = dict(bordercolor=border, lightcolor=PANEL2, darkcolor=PANEL2)

    style.configure('.', background=BG, foreground=FG, font=(FONT, 9),
                    focuscolor=ACCENT, troughcolor=BG)
    style.configure('TFrame', background=BG)
    style.configure('TLabel', background=BG, foreground=FG)
    style.configure('Muted.TLabel', foreground=MUTED)
    style.configure('Title.TLabel', font=(FONT, 13, 'bold'))
    # 分组框
    style.configure('TLabelframe', background=BG, bordercolor=border,
                    lightcolor=BG, darkcolor=BG, relief='solid', borderwidth=1)
    style.configure('TLabelframe.Label', background=BG, foreground=FG, font=(FONT, 9, 'bold'))

    # 按钮：普通 / 主操作 / 危险操作
    style.configure('TButton', background=PANEL2, foreground=FG, padding=(10, 4),
                    anchor='center', **flat)
    style.map('TButton',
              background=[('disabled', BG), ('pressed', border), ('active', hover)],
              foreground=[('disabled', MUTED)],
              lightcolor=[('pressed', border)], darkcolor=[('pressed', border)])
    style.configure('Accent.TButton', background=ACCENT, foreground=accent_fg,
                    font=(FONT, 9, 'bold'), bordercolor=ACCENT,
                    lightcolor=ACCENT, darkcolor=ACCENT)
    style.map('Accent.TButton',
              background=[('disabled', PANEL2), ('active', accent_hover)],
              foreground=[('disabled', MUTED)],
              bordercolor=[('disabled', border)],
              lightcolor=[('disabled', PANEL2), ('active', accent_hover)],
              darkcolor=[('disabled', PANEL2), ('active', accent_hover)])
    style.configure('Build.Accent.TButton', font=(FONT, 11, 'bold'), padding=(36, 7))
    style.configure('Danger.TButton', foreground=C['danger'])

    # 下拉框（含弹出列表）
    style.configure('TCombobox', fieldbackground=PANEL2, background=PANEL2, foreground=FG,
                    arrowcolor=FG, padding=(6, 3), **flat)
    style.map('TCombobox',
              fieldbackground=[('readonly', PANEL2)], foreground=[('readonly', FG)],
              selectbackground=[('readonly', PANEL2)], selectforeground=[('readonly', FG)],
              background=[('active', hover)], bordercolor=[('focus', ACCENT)])
    for key, value in (('background', PANEL2), ('foreground', FG),
                       ('selectBackground', select), ('selectForeground', FG)):
        root.option_add('*TCombobox*Listbox.%s' % key, value)

    style.configure('TCheckbutton', background=BG, foreground=FG,
                    indicatorbackground=PANEL2, indicatorforeground=FG,
                    upperbordercolor=border, lowerbordercolor=border)
    style.map('TCheckbutton', background=[('active', BG)],
              indicatorbackground=[('selected', ACCENT), ('active', hover)],
              indicatorforeground=[('selected', accent_fg)])

    # 卡表：行高跟随字体，高 DPI 下不叠字
    rowheight = tkfont.Font(root=root, font=(FONT, 9)).metrics('linespace') + 8
    style.configure('Treeview', background=PANEL, fieldbackground=PANEL, foreground=FG,
                    rowheight=rowheight, borderwidth=0, bordercolor=border,
                    lightcolor=PANEL, darkcolor=PANEL)
    style.configure('Treeview.Heading', background=PANEL2, foreground=MUTED,
                    relief='flat', padding=(4, 4), **flat)
    style.map('Treeview.Heading', background=[('active', hover)])
    style.map('Treeview', background=[('selected', select)],
              foreground=[('selected', FG)])
    style.configure('Vertical.TScrollbar', background=PANEL2, arrowcolor=MUTED,
                    gripcount=0, **flat)
    style.map('Vertical.TScrollbar', background=[('active', hover)])

    # 页签（改版头部）
    style.configure('TNotebook', background=BG, borderwidth=0)
    style.configure('TNotebook.Tab', background=PANEL2, foreground=MUTED, padding=(16, 7))
    style.map('TNotebook.Tab',
              background=[('selected', PANEL), ('active', hover)],
              foreground=[('selected', FG)])


def _auto_wrap(label):
    """标签换行宽度跟随自身宽度（标签须 fill='x'）。"""
    label.bind('<Configure>', lambda e: label.configure(wraplength=max(e.width - 4, 100)))


class ZebraTree(ttk.Treeview):
    """隔行底色：逻辑层照常 insert / delete，不用关心斑马纹。"""

    _odd = False

    def insert(self, parent, index, iid=None, **kw):
        if self._odd:
            tags = kw.get('tags') or ()
            kw['tags'] = ((tags,) if isinstance(tags, str) else tuple(tags)) + ('zebra',)
        self._odd = not self._odd
        return super().insert(parent, index, iid, **kw)

    def delete(self, *items):
        super().delete(*items)
        self._odd = False          # 清表重填时从头数


class HoverTip:
    """鼠标悬停提示（只读；鼠标移开/切表就收）。"""

    def __init__(self, widget):
        self.widget = widget
        self.tip = None
        self.label = None

    def show(self, text, x, y):
        if not text:
            self.hide()
            return
        if self.tip is None:
            self.tip = tk.Toplevel(self.widget)
            self.tip.wm_overrideredirect(True)
            self.tip.configure(bg=BORDER)
            self.label = tk.Label(self.tip, text=text, justify='left', bg=PANEL, fg=FG,
                                  font=(FONT, 9), padx=9, pady=6, wraplength=380)
            self.label.pack(padx=1, pady=1)
        if self.label.cget('text') != text:
            self.label.configure(text=text)
        self.tip.wm_geometry('+%d+%d' % (x, y))
        self.tip.deiconify()
        self.tip.lift()

    def hide(self):
        if self.tip is not None:
            try:
                self.tip.withdraw()
            except tk.TclError:
                pass


def _rep_icons(root):
    """可替换状态的小圆点图标：绿 = 可替换、黄 = 不可替换（更新包）、灰 = 无索引。"""
    from PIL import Image, ImageDraw, ImageTk
    size, pad = 14, 2
    out = {}
    for key, color in ((REPLACE_OK, C['accent']), (REPLACE_BLOCKED, C['warn']),
                       (REPLACE_NO_INDEX, C['muted'])):
        img = Image.new('RGBA', (size, size), (0, 0, 0, 0))
        ImageDraw.Draw(img).ellipse((pad, pad, size - pad, size - pad), fill=color)
        out[key] = ImageTk.PhotoImage(img, master=root)
    return out


def build_ui(app, parent=None):
    """建全部控件并挂到 `app`。

    `parent=None` → 建在主窗口（卡面重绘原样）；
    传一个 Frame → **整套界面嵌进那个容器**（球员工坊的「卡面」页用），不动窗口标题/几何。
    """
    root = app.root
    host = parent if parent is not None else root
    if parent is None:
        root.title('ef27 卡面重绘 v%s' % VERSION)
        screen_w, screen_h = root.winfo_screenwidth(), root.winfo_screenheight() - 80
        root.geometry('%dx%d' % (min(1460, screen_w), min(780, screen_h)))
        root.minsize(min(1280, screen_w), min(720, screen_h))
        root.configure(bg=BG)
    # 当前卡的原生卡面在哪个更新包里（命中 = ~mods 压不过，替换/出包都禁用）
    app._upd = None
    app._upd_cid = None
    apply_style(root)

    scale = max(root.winfo_fpixels('1i') / 96.0, 1.0)
    build_left(app, host, scale)
    build_right(app, host, scale)


def build_left(app, host, scale, parent=None):
    """左栏：搜索 / 筛选 / 卡表（工坊里当主页面左栏用）。"""
    root = app.root
    left_width = int(LEFT_WIDTH * scale)
    left = ttk.Frame(host, padding=(12, 10, 6, 10), width=left_width)
    left.pack(side='left', fill='y')
    left.pack_propagate(False)      # 筛选结果/计数文字变化时，左栏宽度不跟着变
    ttk.Label(left, text='球员列表', style='Title.TLabel').pack(anchor='w')
    ttk.Label(left, text='存档内的球员卡；点一行进入详情编辑', style='Muted.TLabel').pack(anchor='w')
    app.search = tk.Entry(left, bg=PANEL2, fg=MUTED, insertbackground=FG, relief='flat',
                           highlightthickness=1, highlightbackground=BORDER,
                           highlightcolor=ACCENT,
                           font=(FONT, 10))
    app.search.pack(fill='x', pady=(8, 8), ipady=5)
    app.search.insert(0, SEARCH_HINT)
    app.search.bind('<FocusIn>', app._search_focus_in)
    app.search.bind('<FocusOut>', app._search_focus_out)
    app.search.bind('<KeyRelease>', lambda e: app._fill_tree(app._search_text()))
    # 搜索框右侧的清除按钮（2026-11-30）：点它 = 清空搜索并刷新列表
    app.search_clear = tk.Label(left, text='×', bg=PANEL2, fg=MUTED, cursor='hand2',
                                font=(FONT, 12))
    app.search_clear.place(in_=app.search, relx=1.0, x=-8, rely=0.5, anchor='e')
    app.search_clear.bind('<Button-1>', lambda e: app._clear_search())
    app.root.bind('<Control-f>', app._focus_search)     # Ctrl+F 跳搜索框（界面层，逻辑只管聚焦）
    # 排序 / 范围 / 筛选：两列标签对齐的网格
    filt = ttk.Frame(left)
    filt.pack(fill='x', pady=(0, 8))
    filt.columnconfigure(1, weight=1)
    filt.columnconfigure(3, weight=1)

    def caption(text, r, c=0):
        ttk.Label(filt, text=text, style='Muted.TLabel').grid(
            row=r, column=c, sticky='w', padx=(0 if c == 0 else 8, 6), pady=2)

    def refill(_event=None):
        app._fill_tree(app._search_text())

    caption('排序', 0)
    app.sort_var = tk.StringVar(value='入库顺序（早→晚）')
    sort_box = ttk.Combobox(filt, textvariable=app.sort_var, width=18, state='readonly',
                            values=['入库顺序（早→晚）', '入库顺序（晚→早）', 'OVR'])
    sort_box.grid(row=0, column=1, columnspan=3, sticky='ew', pady=2)
    sort_box.bind('<<ComboboxSelected>>', refill)
    # 范围：两个切换键「官方卡 | 自制卡」，**自制卡那个禁用**（§3.7 待办 9，自制卡重绘坑多，
    # 等坑清完再放开）。判定 = 卡号 agent ≥ 4000（见 load_cards 的 `custom`）。
    caption('范围', 1)
    scope_row = ttk.Frame(filt)
    scope_row.grid(row=1, column=1, columnspan=3, sticky='ew', pady=2)
    app.scope_var = tk.StringVar(value=SCOPES[0])
    app.btn_all = ttk.Button(scope_row, text='全部', width=8,
                             command=lambda: app._set_scope('全部'))
    app.btn_all.pack(side='left', fill='x', expand=True)
    app.btn_official = ttk.Button(scope_row, text=SCOPES[0], width=8,
                                   command=lambda: app._set_scope(SCOPES[0]))
    app.btn_official.pack(side='left', fill='x', expand=True)
    # 2026-12-11 用户要求：暂时灰显「自制卡」（横版逻辑 / 红军与曼联系列渲染 / 出包实测三件待办，
    # 见项目根 TODO.md）。开关在 `redraw_common.CUSTOM_SCOPE_ENABLED`，改 True 就恢复。
    app.btn_custom = ttk.Button(scope_row, text=SCOPES[1], width=8,
                                 state='normal' if CUSTOM_SCOPE_ENABLED else 'disabled',
                                 command=lambda: app._set_scope(SCOPES[1]))
    app.btn_custom.pack(side='left', fill='x', expand=True)
    app._paint_scope()
    # 卡种 / 位置筛选（2026-11-29 从加卡器搬过来）
    caption('卡种', 2)
    app.type_var = tk.StringVar(value='全部')
    app.type_box = ttk.Combobox(filt, textvariable=app.type_var, width=9,
                                 state='readonly', values=['全部'])
    app.type_box.grid(row=2, column=1, sticky='ew', pady=2)
    app.type_box.bind('<<ComboboxSelected>>', refill)
    caption('位置', 2, 2)
    app.pos_var = tk.StringVar(value='全部')
    app.pos_box = ttk.Combobox(filt, textvariable=app.pos_var, width=6,
                                state='readonly', values=['全部'])
    app.pos_box.grid(row=2, column=3, sticky='ew', pady=2)
    app.pos_box.bind('<<ComboboxSelected>>', refill)
    # 可替换性（2026-11-30）：卡面资源是否落在 Download 更新包里 → 出包会不会生效。
    # 三态字段见 `redraw_cards.REPLACE_*`（可替换 / 部分可替换 / 不可替换 / 无索引）。
    caption('可替换', 3)
    app.rep_var = tk.StringVar(value='全部')
    app.rep_box = ttk.Combobox(filt, textvariable=app.rep_var, width=10,
                                state='readonly', values=list(REPLACE_CHOICES))
    app.rep_box.grid(row=3, column=1, sticky='ew', pady=2)
    app.rep_box.bind('<<ComboboxSelected>>', refill)
    ttk.Button(filt, text='重置筛选', width=8, command=app._reset_filters).grid(
        row=3, column=2, columnspan=2, sticky='ew', padx=(8, 0), pady=2)
    # 只看已修改（2026-11-30）：找回「改过但还没出包」的卡
    app.only_dirty = tk.BooleanVar(value=False)
    app.only_dirty_chk = ttk.Checkbutton(filt, text='只看已修改（未出包）',
                                         variable=app.only_dirty, command=refill)
    app.only_dirty_chk.grid(row=4, column=0, columnspan=4, sticky='w', pady=(4, 2))
    cols = ('ovr', 'name', 'id')
    # 计数行先贴底，卡表吃剩余高度
    app.count = ttk.Label(left, text='', style='Muted.TLabel', justify='left',
                          wraplength=left_width - 20)
    app.count.pack(side='bottom', anchor='w', pady=(6, 0))
    wrap = ttk.Frame(left)
    wrap.pack(fill='both', expand=True)
    app.tree = ZebraTree(wrap, columns=cols, show='tree headings', selectmode='browse')
    app.tree.tag_configure('zebra', background=C['zebra'])
    # 第 0 列放「可替换状态」小圆点（绿=可替换 / 黄=不可替换 / 灰=无索引），悬停出详细说明
    app._rep_icons = _rep_icons(root)
    app.tree.heading('#0', text='')
    app.tree.column('#0', width=int(30 * scale), minwidth=int(24 * scale),
                    stretch=False, anchor='center')
    for col, text, width in (('ovr', 'OVR', 42), ('name', '名字', 140), ('id', '卡号', 116)):
        app.tree.heading(col, text=text)
        app.tree.column(col, width=int(width * scale), minwidth=int(36 * scale),
                        anchor='w' if col != 'ovr' else 'center', stretch=col == 'name')
    bar = ttk.Scrollbar(wrap, orient='vertical', command=app.tree.yview)
    app.tree.configure(yscrollcommand=bar.set)
    bar.pack(side='right', fill='y')        # 滚动条先占位，列再宽也挤不掉它
    app.tree.pack(side='left', fill='both', expand=True)
    app.tree.bind('<<TreeviewSelect>>', lambda e: app._on_select())
    # 右键菜单（2026-11-30）：复制卡号 / 复制名字 / 切换「只看已修改」
    app.tree_menu = tk.Menu(root, tearoff=0)
    app.tree_menu.add_command(label='复制卡号', command=app._copy_card_id)
    app.tree_menu.add_command(label='复制名字', command=app._copy_card_name)
    app.tree_menu.add_separator()
    app.tree_menu.add_command(
        label='只看已修改（未出包）',
        command=lambda: (app.only_dirty.set(not app.only_dirty.get()),
                         app._fill_tree(app._search_text())))
    app.tree.bind('<Button-3>', app._tree_menu_popup)
    # 悬停「可替换」圆点 → 详细说明（在基础包 / 在哪个更新包、挡住了哪些层）
    app._rep_tip = HoverTip(app.tree)
    app._slot_tip = HoverTip(root)      # 槽位行的状态圆点共用一套提示

    def _hover(e):
        row = app.tree.identify_row(e.y)
        col = app.tree.identify_column(e.x)
        if row and col == '#0':
            app._rep_tip.show(app._replace_hint(app._card_of(row)),
                              e.x_root + 16, e.y_root + 14)
        else:
            app._rep_tip.hide()

    app.tree.bind('<Motion>', _hover, add='+')
    app.tree.bind('<Leave>', lambda e: app._rep_tip.hide(), add='+')
    app.tree.bind('<Button-1>', lambda e: app._rep_tip.hide(), add='+')



def build_right(app, host, scale, parent=None):
    """右栏：预览 / 槽位 / 动效 / 操作栏（工坊里塞进「卡面」页）。"""
    root = app.root
    right = ttk.Frame(host, padding=(8, 10, 12, 8))
    right.pack(side='left', fill='both', expand=True)

    top = ttk.Frame(right)
    top.pack(fill='x')
    app.head = ttk.Label(top, text='未选卡', style='Title.TLabel')
    app.head.pack(side='left')
    app.status = ttk.Label(top, text='', style='Muted.TLabel')
    app.status.pack(side='right')
    # 流程提示放在标题同一行（最后 pack：宽度不够时先裁它）
    ttk.Label(top, style='Muted.TLabel',
              text='选卡 → 槽位「选图」→ 看大图右栏「新版」→「出包」写进 ~mods，重开游戏生效'
              ).pack(side='left', padx=(18, 0))
    top.pack_configure(pady=(0, 6))

    # 底部固定区：**必须先于预览区 pack**，窗口高度不够时被压缩的是上面，而不是「出包」
    app.log = ttk.Label(right, text='', style='Muted.TLabel', justify='left')
    app.log.pack(side='bottom', fill='x', pady=(4, 0))
    _auto_wrap(app.log)
    actions = ttk.Frame(right)
    actions.pack(side='bottom', fill='x', pady=(6, 0))
    tk.Frame(right, height=1, bg=BORDER).pack(side='bottom', fill='x', pady=(6, 0))

    # 内容区：两排卡片铺满右侧；多出来的高度主要给预览排
    body = ttk.Frame(right)
    body.pack(fill='both', expand=True)
    body.columnconfigure(0, weight=1)
    body.rowconfigure(0, weight=3)
    body.rowconfigure(1, weight=1)
    row = ttk.Frame(body)
    row.grid(row=0, column=0, sticky='nsew')
    row.rowconfigure(0, weight=1)
    for column, weight in enumerate((2, 1, 1)):
        row.columnconfigure(column, weight=weight)
    big_box = ttk.LabelFrame(row, text='大图预览 · 拖动=动人物　Shift=微调　滚轮=缩放　双击=复位',
                             padding=8)
    big_box.grid(row=0, column=0, sticky='nsew')
    # 画布本身不加边框/内边距：拖动坐标按控件左上角算
    app.canvas = tk.Label(big_box, bg=PANEL, bd=0, cursor='fleur')
    app.canvas.pack(expand=True)      # 只居中、不拉伸
    # 大图（对比图右栏「新版」）拖动/缩放：只调人物 _l 的摆放，出包时按这个位置写进容器
    for seq, fn in (('<Button-1>', app._big_press),
                    ('<B1-Motion>', app._big_motion),
                    ('<ButtonRelease-1>', app._big_release),
                    ('<MouseWheel>', app._big_wheel),
                    ('<Double-Button-1>', app._big_reset)):
        app.canvas.bind(seq, fn)
    small_box = ttk.LabelFrame(row, text='列表小图 _（180×180）', padding=8)
    small_box.grid(row=0, column=1, sticky='nsew', padx=(10, 0))
    app.small_canvas = tk.Label(small_box, bg=PANEL, bd=0, cursor='fleur')
    app.small_canvas.pack()
    app.small_canvas.bind('<Button-1>', app._small_press)
    app.small_canvas.bind('<B1-Motion>', app._small_motion)
    app.small_canvas.bind('<ButtonRelease-1>', app._small_release)
    app.small_canvas.bind('<MouseWheel>', app._small_wheel)
    app.small_canvas.bind('<Double-Button-1>', app._small_reset)
    ttk.Label(small_box, style='Muted.TLabel', justify='left',
              text='拖动=人物 · Shift+拖动=背景\n滚轮=缩放 · 双击=复位'
              ).pack(anchor='w', pady=(6, 0))
    # ---------------------------------------------------------------- 隐藏的渲染/预览选项
    #
    # 2026-11-29 用户要求「把预览渲染配置这些设置全部隐藏」：这一组控件**都还建着**
    # （变量/回调/状态全在，代码照常读写），只是不 `pack` 进布局 → 界面上看不见。
    # 要恢复哪一组，把对应那一行的 `.pack(...)` 加回来即可：
    #   fill_row     小图背景下拉（决定 `_` 出包时烘什么底）
    #   half_row     「底纹只铺上半张（羽化）」
    #   date_row     日期角标 日/月/年 输入（写进 f09）——**v0.6.3 已放回来，见上面**
    #   land_zoom_box 横版显示倍率 1×/1.5×
    #   anim_row     「动态背景」+ 动效层 + 模式 + 叠加流光
    #   anim_row2    「开动态图时关掉静态背景」
    fill_row = ttk.Frame(small_box)
    ttk.Label(fill_row, text='小图背景', style='Muted.TLabel').pack(side='left')
    # 默认 = b02（原生小图背景）；m01 是横版卡背景，能用的非原生做法（2026-11-29 用户改）
    app.fill_var = tk.StringVar(value='b02 底纹（原生）')
    combo = ttk.Combobox(fill_row, textvariable=app.fill_var, width=16, state='readonly',
                         values=['透明', 'f01 底纹', 'm01 底纹', 'b02 底纹（原生）',
                                 '深灰', '自选图片…'])
    combo.pack(side='left', padx=4)
    combo.bind('<<ComboboxSelected>>', lambda e: app._on_fill_change())
    half_row = ttk.Frame(small_box)
    app.half_bg = tk.BooleanVar(value=bool(preview.HALF_BG))
    ttk.Checkbutton(half_row, text='底纹只铺上半张（羽化）', variable=app.half_bg,
                    command=app._on_half_bg).pack(side='left')
    # 日期角标：三个输入框（日 / 月 / 年）。2026-11-29 用户要求「放出来 + 日/年限制两位数 + 提示」：
    # 日、年两个 Entry 挂 `validate='key'`，只吃 0~2 位数字（粘贴/输入超长直接被挡）；
    # 月是下拉；范围/月份天数不对时 `_on_date_change()` 在状态栏说明（不再静默）。
    date_row = ttk.Frame(small_box)
    date_row.pack(anchor='w', pady=(8, 0))
    ttk.Label(date_row, text='日期角标', style='Muted.TLabel').pack(side='left')
    app._digits2_vcmd = (app.root.register(app._only_two_digits), '%P')
    app.date_day = tk.StringVar(value='')
    app.date_month = tk.StringVar(value='')
    app.date_year = tk.StringVar(value='')
    app.date_day_entry = tk.Entry(
        date_row, textvariable=app.date_day, width=3, justify='center',
        validate='key', validatecommand=app._digits2_vcmd,
        bg=PANEL2, fg=FG, insertbackground=FG, relief='flat',
        highlightthickness=1, highlightbackground=BORDER,
        highlightcolor=ACCENT, font=(FONT, 9))
    app.date_day_entry.pack(side='left', padx=(4, 2), ipady=2)
    app.date_month_box = ttk.Combobox(
        date_row, textvariable=app.date_month, width=5, state='readonly',
        values=list(MONTHS))
    app.date_month_box.pack(side='left', padx=2)
    app.date_year_entry = tk.Entry(
        date_row, textvariable=app.date_year, width=4, justify='center',
        validate='key', validatecommand=app._digits2_vcmd,
        bg=PANEL2, fg=FG, insertbackground=FG, relief='flat',
        highlightthickness=1, highlightbackground=BORDER,
        highlightcolor=ACCENT, font=(FONT, 9))
    app.date_year_entry.pack(side='left', padx=2, ipady=2)
    for w in (app.date_day_entry, app.date_year_entry):
        w.bind('<Return>', lambda e: app._on_date_change())
        w.bind('<FocusOut>', lambda e: app._on_date_change())
    app.date_month_box.bind('<<ComboboxSelected>>', lambda e: app._on_date_change())
    app.date_month_box.bind('<FocusOut>', lambda e: app._on_date_change())
    app._date_hint = ttk.Label(small_box, text='日 / 月 / 年，如 11 Jan 15',
                                style='Muted.TLabel', wraplength=200, justify='left')
    app._date_hint.pack(anchor='w', pady=(2, 0))
    # 横版卡：常显在主界面右栏。渲染固定官方 180×120（1:1），**显示**可按倍率放大（最近邻）
    land_box = ttk.LabelFrame(row, text='横版 180×120（1.5× 渲染）', padding=8)
    land_box.grid(row=0, column=2, sticky='nsew', padx=(10, 0))
    land_head = ttk.Frame(land_box)      # 只放隐藏的倍率下拉，保持原有父子关系
    # 联动开关：**默认开且不再显示按钮**（2026-11-29 用户：横版坐标不进包，
    # 让小图 `_` 和横版永远是同一取景，省得调完发现成品没变）。
    # 控件还留着（不进布局 → 不可见），`land_link.get()` 照样能读到；要恢复显示就 `.pack()` 回来。
    app.land_link = tk.BooleanVar(value=True)
    app.land_link_chk = ttk.Checkbutton(land_box, text='联动小图 `_`（改一边两边一起动）',
                                         variable=app.land_link)
    app.land_zoom = tk.StringVar(value='1×')
    app.land_zoom_box = ttk.Combobox(land_head, textvariable=app.land_zoom, width=4,
                                      state='readonly', values=['1×', '1.5×'])  # 隐藏：见上
    app.land_zoom_box.bind('<<ComboboxSelected>>', lambda e: app._draw_land())
    app.land_canvas = tk.Label(land_box, bg=PANEL, bd=0, cursor='fleur')
    app.land_canvas.pack()
    # 横版人像拖动/缩放：改的就是小图 `_` 的布局（同一张纹理），所以两边同步刷新
    app.land_canvas.bind('<Button-1>', app._land_press)
    app.land_canvas.bind('<B1-Motion>', app._land_motion)
    app.land_canvas.bind('<ButtonRelease-1>', app._land_release)
    app.land_canvas.bind('<MouseWheel>', app._land_wheel)
    app.land_canvas.bind('<Double-Button-1>', app._land_reset)
    ttk.Label(land_box, style='Muted.TLabel', justify='left',
              text='与小图 _ 联动：改一边两边一起动\n拖动=移人像　滚轮=缩放　双击=复位'
              ).pack(anchor='w', pady=(6, 0))
    # 「复位布局」放在这里（原「保存横版图」的位置）：只清本卡的预览摆放，不动已出的包
    ttk.Button(land_box, text='复位本卡摆放',
               command=app._reset_layout).pack(fill='x', pady=(8, 0))
    anim_row = ttk.Frame(right)          # 隐藏：见上（动态背景 + 动效层 + 模式 + 流光）
    app.anim_on = tk.BooleanVar(value=False)
    app.anim_chk = ttk.Checkbutton(anim_row, text='动态背景', variable=app.anim_on,
                                    command=app._on_anim_toggle)
    app.anim_chk.pack(side='left')
    app.anim_layer = tk.StringVar(value='')
    app.anim_layer_box = ttk.Combobox(anim_row, textvariable=app.anim_layer, width=15,
                                       state='readonly', values=[])
    app.anim_layer_box.pack(side='left', padx=(6, 2))
    app.anim_layer_box.bind('<<ComboboxSelected>>', lambda e: app._on_anim_change())
    app.anim_mode = tk.StringVar(value='背景（人物遮罩）')
    mode_box = ttk.Combobox(anim_row, textvariable=app.anim_mode, width=8, state='readonly',
                            values=list(anim_preview.MODES))
    mode_box.pack(side='left', padx=(2, 6))
    mode_box.bind('<<ComboboxSelected>>', lambda e: app._on_anim_change())
    app.anim_glow = tk.BooleanVar(value=True)
    ttk.Checkbutton(anim_row, text='叠加流光 f10', variable=app.anim_glow,
                    command=app._on_anim_change).pack(side='left', padx=(0, 6))
    ttk.Label(anim_row, style='Muted.TLabel',
              text='真实动效层（USM）：首次导出约 2~4 秒，黑底=不发光，默认加色').pack(side='left')
    anim_row2 = ttk.Frame(right)         # 隐藏：见上（开动态图时关掉静态背景）
    app.hide_bg = tk.BooleanVar(value=True)
    ttk.Checkbutton(anim_row2, text='开动态图时关掉静态背景', variable=app.hide_bg,
                    command=app._on_hide_bg_with_anim).pack(side='left')
    ttk.Label(anim_row2, style='Muted.TLabel',
              text='（只在动态背景开着时生效：底图 f01/m01 不铺，动效帧直接当底）').pack(side='left')

    lower = ttk.Frame(body)
    lower.grid(row=1, column=0, sticky='nsew')
    lower.rowconfigure(0, weight=1)
    box = ttk.LabelFrame(lower, text='替换槽位', padding=(10, 6))
    box.grid(row=0, column=0, sticky='nsew', pady=(8, 0))
    box.columnconfigure(0, weight=1)
    app.slots_frame = ttk.Frame(box)
    app.slots_frame.grid(row=1, column=0, sticky='ew')
    app.slots_frame.columnconfigure(0, weight=1)
    app._f09_open = False
    app.f09_toggle = ttk.Button(box, text='▸ 角标 f09（直接替换图片）',
                                 command=app._toggle_f09)
    app.f09_toggle.grid(row=2, column=0, sticky='w', pady=(4, 0))
    app.f09_frame = ttk.Frame(box)      # 默认折叠，不 grid
    app.f09_frame.columnconfigure(0, weight=1)
    app.f09_frame.bind('<Map>', lambda e: app.f09_frame.grid_configure(sticky='ew'))
    build_slot_rows(app)
    movie_holder = ttk.Frame(lower)
    movie_holder.grid(row=0, column=1, sticky='nsew')
    # 零高占位：动效块重新 pack 时插在它前面
    app.movie_row_before = ttk.Frame(movie_holder)
    app.movie_row_before.pack(side='bottom')
    build_movie_row(app, movie_holder)   # 动效影片（整期共享）—— 换片/导出/还原

    def fit_lower(_event=None):
        """动效块显示时两张卡平分宽度；隐藏时槽位卡铺满整排。"""
        shown = bool(app.movie_row.winfo_manager())
        lower.columnconfigure(0, weight=1, uniform='half' if shown else '')
        lower.columnconfigure(1, weight=1 if shown else 0, uniform='half' if shown else '')
        movie_holder.grid_configure(padx=(10, 0) if shown else 0)
        if shown:      # 重新 pack 时传什么参数都行，这里统一撑满、与槽位卡等高
            app.movie_row.pack_configure(fill='both', expand=True, pady=(8, 0))

    app.movie_row.bind('<Map>', fit_lower)
    app.movie_row.bind('<Unmap>', fit_lower)
    fit_lower()

    # 操作栏：左 = 常用，中 = 清除/还原，右 = 主操作
    ttk.Button(actions, text='重读原版图', command=lambda: app._request(refetch=True)).pack(side='left')
    ttk.Button(actions, text='打开输出目录', command=app._open_out).pack(side='left', padx=(6, 0))
    tk.Frame(actions, width=1, bg=BORDER).pack(side='left', fill='y', padx=14)
    ttk.Button(actions, text='清除已选图片', command=app._clear_images).pack(side='left')
    ttk.Button(actions, text='卸载本卡修改', command=app._do_revert).pack(side='left', padx=6)
    ttk.Button(actions, text='卸载全部修改', style='Danger.TButton',
               command=app._do_revert_all).pack(side='left')
    # 「出包后直接装进 ~mods」开关已取消：现在**出包就是直接写 ~mods**，
    # 只有写失败才落 `cards\<卡号>\` 并提示手动放置（2026-11-29 用户要求）。
    # 变量保留（老脚本可能读），不再有对应控件。
    app.auto_install = tk.BooleanVar(value=True)
    app.build_btn = ttk.Button(actions, text='出包到 ~mods', style='Build.Accent.TButton',
                                command=app._do_build)
    app.build_btn.pack(side='right')

    # 「动效块」显隐（2026-11-30）：勾选 = **屏蔽/隐藏**右栏「动效影片」整块，状态写进 `ui-config.json`
    # 的 `movie_block`（true = 屏蔽）；Ctrl+M 同样一键切换。预览动效、静态卡面不受影响。
    # `hide_movie_toggle = true` 时**连这个勾选框本身也不显示**（只能改配置文件；Ctrl+M 仍可用）。
    app.movie_block_var = tk.BooleanVar(value=not bool(getattr(app, 'movie_visible', True)))
    app.movie_toggle_btn = ttk.Checkbutton(top, text='隐藏动效块', variable=app.movie_block_var,
                                            command=app._on_movie_toggle)
    if not redraw_common.ui_config().get('hide_movie_toggle', False):
        app.movie_toggle_btn.pack(side='right', padx=(0, 12))
    app.root.bind('<Control-m>', app._toggle_movie_row)



def build_movie_row(app, parent):
    """右栏「动效影片（只换 f02 主体动效 · 整期共享）」块；显隐由 `movie_block` 控制。"""
    box = ttk.LabelFrame(parent, text='动效影片', padding=(10, 6))
    app.movie_row = box
    # `movie_block=true` = **屏蔽**这一块（用户口径：block 就是隐藏），false = 显示
    app.movie_visible = not bool(redraw_common.ui_config().get('movie_block', False))
    ttk.Label(box, text='只换 f02 主体动效 · 整期共享（右下角「出包到 ~mods」会自动带上它）',
              foreground=WARN).pack(anchor='w')
    app.movie_state = ttk.Label(box, text='选卡后显示', foreground=MUTED,
                                wraplength=420, justify='left')
    app.movie_state.pack(anchor='w', pady=(2, 0))
    app.movie_affect = ttk.Label(box, text='', foreground=MUTED,
                                 wraplength=420, justify='left')
    app.movie_affect.pack(anchor='w')
    btns = ttk.Frame(box)
    btns.pack(fill='x', pady=(4, 0))
    for column in range(2):
        btns.columnconfigure(column, weight=1, uniform='movie')
    # 四个入口排 2×2：选片 / 库里选 / 导出原片 / 清除（安装与卸载由主按钮统一处理）
    specs = (('输入动态背景', app._movie_pick, 'TButton', False),
             ('库中动态背景', app._movie_library, 'TButton', True),
             ('导出原片', app._movie_extract, 'TButton', True),
             ('清除', app._movie_clear, 'TButton', True))
    for i, (text, command, btn_style, enabled) in enumerate(specs):
        btn = ttk.Button(btns, text=text, width=13, style=btn_style, command=command)
        if not enabled:
            btn.state(['disabled'])
        btn.grid(
            row=i // 2, column=i % 2, sticky='ew', padx=(0 if i % 2 == 0 else 6, 0), pady=2)
    app.movie_usm = None
    app._movie_usm_label = ttk.Label(box, text='未选影片文件', style='Muted.TLabel',
                                      wraplength=420, justify='left')
    app._movie_usm_label.pack(anchor='w', pady=(2, 0))
    if app.movie_visible:
        box.pack(fill='both', expand=True, pady=(8, 0))

# ---------------------------------------------------------------- 显隐（配置文件 / 勾选框 / Ctrl+M）


def add_slot_row(app, parent, name, text, row, with_export=True):
    """一行槽位：文字（层名+尺寸）→ 状态 → 导出 ‖ 竖线 ‖ 选图 → 清除。

    `app.rows[name]` 存 label/state/pick/clear/export（`export` 可能是 None，见 f09）。
    f09 只用来替换图片、不参与「导出成品」，所以不带导出按钮。
    """
    frame = ttk.Frame(parent)
    frame.grid(row=row, column=0, sticky='ew', pady=2)
    frame.columnconfigure(1, weight=1)
    label = ttk.Label(frame, text=text, width=22)
    label.grid(row=0, column=0, sticky='w')
    state = ttk.Label(frame, text='—', width=18, style='Muted.TLabel', compound='left')
    state.grid(row=0, column=1, sticky='ew')
    # 悬停状态文字 → 说明这一层为什么能/不能换（和卡表同一套 绿/黄/灰 圆点）
    state.bind('<Enter>', lambda e, n=name: app._slot_tip.show(
        app._slot_hint(n), e.x_root + 16, e.y_root + 14))
    state.bind('<Leave>', lambda e: app._slot_tip.hide())
    col = 2
    export = None
    if with_export:
        # 导出贴在小图/立绘/底纹的文字信息这一侧（左），用竖线与「选图 / 清除」隔开
        export = ttk.Button(frame, text='导出', width=6, command=lambda: app._export_slot(name))
        export.grid(row=0, column=col, padx=(6, 8))
        col += 1
        ttk.Separator(frame, orient='vertical').grid(row=0, column=col, sticky='ns', padx=(0, 8))
        col += 1
    pick = ttk.Button(frame, text='选图', width=6, command=lambda: app._pick(name))
    pick.grid(row=0, column=col, padx=(0, 2))
    clear = ttk.Button(frame, text='清除', width=6, command=lambda: app._clear(name))
    clear.grid(row=0, column=col + 1)
    app.rows[name] = {'label': label, 'state': state, 'pick': pick, 'clear': clear,
                      'export': export}


def build_slot_rows(app):
    """按「小图 → 人物 → 底纹 →（折叠）f09」重建槽位表。"""
    for child in app.slots_frame.winfo_children():
        child.destroy()
    for child in app.f09_frame.winfo_children():
        child.destroy()
    app.rows = {}
    # 2026-11-28 用户：三排顺序倒过来（小图 → 人物 → 底纹）
    from core import shop as _shop
    is_tool = (_shop.card_kind(app.current) == 'tool'
               or (getattr(app, '_draft', None) and hasattr(app, '_draft_id')
                   and str(app.current) == str(app._draft_id())))
    if is_tool:
        # 本工坊卡面：官方式（f01 背景 / f04 大图框 / m06 横版框 / m01 横版底 / 人物 / 小图）
        preset_bar = ttk.Frame(app.slots_frame)
        preset_bar.grid(row=0, column=0, sticky='ew', pady=(0, 4))
        ttk.Button(preset_bar, text='一键配置 f01/f04/m06/m01 + f02',
                   command=app._pick_cardface_preset).pack(side='left')
        ttk.Label(preset_bar, text='组合在 app\\data\\cardface-presets.json',
                  style='Muted.TLabel').pack(side='left', padx=8)
        specs = [('f01', '底纹 f01  240×340'),
                 ('f04', '大图框 f04  240×340'),
                 ('m06', '横版框 m06  180×120'),
                 ('m01', '横版底 m01  180×120'),
                 ('_l', '立绘 _l  512×736 透明'),
                 ('_', '小图 _  180×180')]
    elif _shop.is_custom(app.current):
        # 自制卡：整卡面 / 立绘 / 小图（_b/_m 由 redraw_shop 从 `_` 推导）
        specs = [('f', '整卡面 f  512×512'),
                 ('_l', '立绘 _l  512×736 透明'),
                 ('_', '小图 _  180×180')]
    else:
        specs = [('_', '小图 _  180×180'),
                 ('_l', '立绘 _l  240×340 透明'),
                 ('f01', '底纹 f01  240×340')]
    for i, (name, text) in enumerate(specs):
        add_slot_row(app, app.slots_frame, name, text, i + (1 if is_tool else 0))
    # f09 直接替换图片放折叠区，默认不展开（不带导出按钮）；自制卡没有 f09
    if not is_tool and not _shop.is_custom(app.current):
        add_slot_row(app, app.f09_frame, 'f09', '角标 f09  240×340', 0, with_export=False)
    elif is_tool:
        add_slot_row(app, app.f09_frame, 'f09', '角标 f09  240×340', 0, with_export=False)
