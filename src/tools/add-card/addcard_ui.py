# -*- coding: utf-8 -*-
"""加卡器界面层（Tkinter/ttk）。**优化界面只改这个文件，不要动 addcard.py 的数据逻辑。**

拆出来的目的：UI 可以交给别人单独改；加卡/删除/改队/存档读写全部还在 addcard.py。

约定（改 UI 前先看这里）：
- 只 `import addcard as core`，并在 `gui()` 开头调 `_sync()` 把 core 的当前名字同步到本模块。
  **不要**在模块顶层写 `from addcard import *`：发行版里 `apply_root()` 会在 import 后重绑
  ROOT / DB / BACKUPS / LOG 这些路径，顶层导入会拿到旧值（None 或开发机路径）。
- 界面只消费这些数据：`load_rows()` 的行（字段见 addcard 的 `load_rows`）、`add_cards()` 的返回值、
  `team_label()` / `type_label()` 之类的显示辅助函数。改 UI 不要改这些字段名与函数签名。
- 预览图不是网页元素：PIL 合成 240x340 图 → `_png_bytes()` → `tk.PhotoImage` → 贴到 `ttk.Label`。
- 主窗口布局是 grid：顶部筛选 / 表格(weight=1)+固定宽度预览栏 / 操作栏 / 状态栏；
  **不要改回 pack**（老坑：按钮被挤进缝隙）。
- 配色、字体、控件样式集中在 `UI_COLORS` / `_ui_theme()`。
"""
import sys

import addcard as core


def _sync():
    """把 core 的当前名字同步进本模块全局（apply_root 之后路径才算最终值）。"""
    g = globals()
    for k, v in vars(core).items():
        if not k.startswith("__"):
            g[k] = v
    return g


def fit_geometry(geom, screen_w, screen_h, margin=40):
    """把上次保存的窗口几何夹进屏幕。
    窗口（含边框）比屏幕还大时，系统会把它推到屏幕外，右侧按钮列/预览列就像被「折叠」了。"""
    m = re.match(r"^\s*(\d+)x(\d+)(?:([-+]-?\d+)([-+]-?\d+))?\s*$", str(geom or ""))
    if not m:
        return geom

    def num(s):
        return int(s.replace("+", "", 1) if s.startswith("+-") else s.replace("+", ""))

    w = max(720, min(int(m.group(1)), screen_w - margin))
    h = max(480, min(int(m.group(2)), screen_h - margin - 50))
    if m.group(3) is None:
        return "%dx%d" % (w, h)
    x = min(max(num(m.group(3)), 0), max(0, screen_w - w - margin // 2))
    y = min(max(num(m.group(4)), 0), max(0, screen_h - h - margin))
    return "%dx%d+%d+%d" % (w, h, x, y)

# ---------------- 主题（改配色/字体只动这里） ----------------
UI_VERSION = 2          # 列布局版本：旧版保存的列宽不再套用到新布局
UI_COLORS = {
    "bg": "#11151c", "panel": "#181e28", "field": "#222b39", "hover": "#2b3647",
    "border": "#2e394b", "text": "#e6ebf2", "muted": "#8f9db3", "zebra": "#1c2330",
    "accent": "#35c77a", "accent_hi": "#52d891", "accent_fg": "#06180e",
    "select": "#23704d", "warn": "#f0b14a", "danger": "#f27474",
}


def _ui_theme(root):
    """基于 clam 的深色主题（系统原生主题改不了底色）。"""
    from tkinter import font as tkfont, ttk
    c = UI_COLORS
    families = set(tkfont.families(root))
    family = next((f for f in ("Microsoft YaHei UI", "Microsoft YaHei", "Noto Sans CJK SC")
                   if f in families), tkfont.nametofont("TkDefaultFont").actual("family"))
    for name in ("TkDefaultFont", "TkTextFont", "TkHeadingFont", "TkMenuFont"):
        tkfont.nametofont(name).configure(family=family, size=10)
    line = tkfont.nametofont("TkDefaultFont").metrics("linespace")

    root.configure(bg=c["bg"])
    st = ttk.Style(root)
    st.theme_use("clam")
    st.configure(".", background=c["bg"], foreground=c["text"], bordercolor=c["border"],
                 lightcolor=c["border"], darkcolor=c["border"], troughcolor=c["bg"],
                 focuscolor=c["accent"], selectbackground=c["select"], selectforeground="#ffffff",
                 insertcolor=c["text"])
    st.configure("Panel.TFrame", background=c["panel"])
    st.configure("Panel.TLabel", background=c["panel"])
    st.configure("PanelMuted.TLabel", background=c["panel"], foreground=c["muted"])
    st.configure("PanelTitle.TLabel", background=c["panel"], font=(family, 13, "bold"))
    st.configure("PanelWarn.TLabel", background=c["panel"], foreground=c["warn"])
    st.configure("Muted.TLabel", foreground=c["muted"])
    st.configure("Warn.TLabel", foreground=c["warn"])
    st.configure("Danger.TLabel", foreground=c["danger"])
    st.configure("Count.TLabel", font=(family, 11, "bold"))

    for kind in ("TEntry", "TCombobox"):
        st.configure(kind, fieldbackground=c["field"], background=c["field"], foreground=c["text"],
                     arrowcolor=c["muted"], padding=(6, 4), lightcolor=c["field"], darkcolor=c["field"])
        st.map(kind, bordercolor=[("focus", c["accent"])],
               lightcolor=[("focus", c["accent"])],
               fieldbackground=[("readonly", c["field"])],
               foreground=[("readonly", c["text"])],
               background=[("active", c["hover"])],
               selectbackground=[("readonly", c["field"])],
               selectforeground=[("readonly", c["text"])])
    for key, val in (("background", c["field"]), ("foreground", c["text"]),
                     ("selectBackground", c["select"]), ("selectForeground", "#ffffff")):
        root.option_add("*TCombobox*Listbox." + key, val)

    def button(style, bg, fg, hi, **kw):
        st.configure(style, background=bg, foreground=fg, bordercolor=bg, lightcolor=bg,
                     darkcolor=bg, padding=(14, 5), anchor="center", **kw)
        st.map(style,
               background=[("disabled", c["panel"]), ("pressed", hi), ("active", hi)],
               foreground=[("disabled", "#5c687c")],
               bordercolor=[("disabled", c["border"]), ("focus", c["accent"])],
               lightcolor=[("disabled", c["panel"]), ("pressed", hi), ("active", hi)],
               darkcolor=[("disabled", c["panel"]), ("pressed", hi), ("active", hi)])

    button("TButton", c["field"], c["text"], c["hover"])
    button("TMenubutton", c["field"], c["text"], c["hover"], arrowcolor=c["muted"])
    button("Accent.TButton", c["accent"], c["accent_fg"], c["accent_hi"], font=(family, 10, "bold"))

    # 开关/分段按钮：选中即高亮（替代 clam 那个难看的勾选框）
    for style, base in (("Chip.TCheckbutton", "TCheckbutton"), ("Seg.TRadiobutton", "TRadiobutton")):
        st.layout(style, st.layout("Toolbutton"))
        st.configure(style, background=c["field"], foreground=c["muted"], padding=(12, 5),
                     relief="flat", borderwidth=1, bordercolor=c["field"],
                     lightcolor=c["field"], darkcolor=c["field"], anchor="center")
        on = c["select"]
        st.map(style,
               background=[("disabled", c["panel"]), ("selected", on), ("active", c["hover"])],
               foreground=[("disabled", "#5c687c"), ("selected", "#ffffff"), ("active", c["text"])],
               lightcolor=[("selected", on), ("active", c["hover"])],
               darkcolor=[("selected", on), ("active", c["hover"])],
               bordercolor=[("focus", c["accent"]), ("selected", on)],
               relief=[("selected", "flat"), ("pressed", "flat")])

    st.configure("Treeview", background=c["panel"], fieldbackground=c["panel"],
                 foreground=c["text"], rowheight=line + 10, borderwidth=0)
    # map 整个覆盖掉默认值：顺带绕开 Tk 8.6.9 行标签颜色不生效的问题
    st.map("Treeview", background=[("selected", c["select"])], foreground=[("selected", "#ffffff")])
    st.configure("Treeview.Heading", background=c["field"], foreground=c["muted"], relief="flat",
                 padding=(6, 6), bordercolor=c["border"], lightcolor=c["field"], darkcolor=c["field"])
    st.map("Treeview.Heading", background=[("active", c["hover"])], foreground=[("active", c["text"])])
    for kind in ("Vertical.TScrollbar", "Horizontal.TScrollbar"):
        st.configure(kind, background=c["hover"], troughcolor=c["panel"], bordercolor=c["panel"],
                     lightcolor=c["hover"], darkcolor=c["hover"], arrowcolor=c["muted"],
                     gripcount=0, arrowsize=13)
        st.map(kind, background=[("active", "#3c4a61"), ("disabled", c["panel"])],
               lightcolor=[("disabled", c["panel"])], darkcolor=[("disabled", c["panel"])])


def _ui_dark_titlebar(win):
    """Windows 10/11 深色标题栏；其他系统或旧版本静默忽略。"""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        win.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(win.winfo_id())
        on = ctypes.c_int(1)
        for attr in (20, 19):
            if ctypes.windll.dwmapi.DwmSetWindowAttribute(
                    hwnd, attr, ctypes.byref(on), ctypes.sizeof(on)) == 0:
                break
    except Exception:
        pass

def _png_bytes_of(img):
    import io
    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="PNG")
    return buf.getvalue()


def gui():
    _sync()
    import tkinter as tk
    from tkinter import messagebox, ttk


    cfg = load_settings()
    flt = cfg.get("filters") if isinstance(cfg.get("filters"), dict) else {}
    try:
        map_state = core.anim_map_state()
    except Exception as exc:  # noqa: BLE001
        map_state = {"fallback": True, "reason": str(exc), "rows": {}}
    root = tk.Tk()
    title = ("ef27 养成版 · 加卡器 v%s · %s（原版/自制 · PID 卡种 / 筛选 / 排序 / 批次撤销）"
             % (VERSION, core.CACHE_VER))
    if (map_state or {}).get("fallback"):
        title += " · 正在使用旧表"
    root.title(title)
    root.geometry(fit_geometry(cfg.get("geometry") or "1460x860",
                               root.winfo_screenwidth(), root.winfo_screenheight()))
    # 用 grid 布局：第 0 列（表格）吃掉多余宽度，按钮列/预览列固定宽度，
    # 窗口再小也不会把右侧按钮压成一两个字（旧版 pack 顺序错误导致按钮挤在表格与预览之间的缝里）
    root.minsize(1080, 640)
    _ui_theme(root)
    _ui_dark_titlebar(root)
    C = UI_COLORS
    root.columnconfigure(0, weight=1)
    root.rowconfigure(1, weight=1)

    # ---- 顶部：第一行 搜索/数据源/开关，第二行 下拉筛选 ----
    top = ttk.Frame(root, padding=(12, 10, 12, 8))
    top.grid(row=0, column=0, sticky="ew")
    top.columnconfigure(0, weight=1)

    bar = ttk.Frame(top)
    bar.grid(row=0, column=0, sticky="ew")
    # 多余宽度给空列（第 6 列），搜索框不伸缩，避免把右侧控件挤出窗口
    bar.columnconfigure(6, weight=1)
    q = tk.StringVar(value=str(flt.get("search") or ""))
    search = ttk.Entry(bar, textvariable=q, width=30)
    search.grid(row=0, column=0, sticky="ns")
    hint = tk.Label(search, text="搜索 卡号 / 球员 / 设计码 / 设计名", bg=C["field"],
                    fg=C["muted"], bd=0, padx=0, pady=0, cursor="xterm")
    hint.bind("<Button-1>", lambda e: search.focus_set())

    def toggle_hint(*_):
        if q.get():
            hint.place_forget()
        else:
            hint.place(x=9, rely=0.5, anchor="w")

    q.trace_add("write", toggle_hint)
    toggle_hint()
    ttk.Button(bar, text="✕", width=2, style="TButton",
               command=lambda: (q.set(""), search.focus_set())).grid(row=0, column=1, padx=(4, 16))

    src_saved = str(flt.get("source") or "原版")
    src_var = tk.StringVar(value=src_saved if src_saved in ("原版", "自制") else "原版")
    seg = ttk.Frame(bar)
    seg.grid(row=0, column=2, padx=(0, 16))
    for i, name in enumerate(("原版", "自制")):
        ttk.Radiobutton(seg, text=name, value=name, variable=src_var, width=5,
                        style="Seg.TRadiobutton").grid(row=0, column=i, padx=(0, 1))

    only_new = tk.BooleanVar(value=bool(flt.get("only_new", True)))
    ttk.Checkbutton(bar, text="只看未拥有", variable=only_new,
                    style="Chip.TCheckbutton").grid(row=0, column=3, padx=(0, 6))
    only_ref = tk.BooleanVar(value=bool(flt.get("only_ref", False)))
    ref_chk = ttk.Checkbutton(bar, text="只看有官方数据", variable=only_ref,
                              style="Chip.TCheckbutton")
    ref_chk.grid(row=0, column=4, padx=(0, 6))
    lang_zh = tk.BooleanVar(value=bool(cfg.get("lang_zh", False)))
    ttk.Checkbutton(bar, text="中文名", variable=lang_zh,
                    style="Chip.TCheckbutton").grid(row=0, column=5)
    reset_btn = ttk.Button(bar, text="重置筛选")
    reset_btn.grid(row=0, column=7, padx=(8, 6))
    reload_btn = ttk.Button(bar, text="刷新 F5")
    reload_btn.grid(row=0, column=8)

    bar2 = ttk.Frame(top)
    bar2.grid(row=1, column=0, sticky="ew", pady=(8, 0))
    bar2.columnconfigure(10, weight=1)

    def field(col, text, var, width, values, state="normal"):
        ttk.Label(bar2, text=text, style="Muted.TLabel").grid(row=0, column=col, sticky="w")
        box = ttk.Combobox(bar2, textvariable=var, values=values, width=width, state=state)
        box.grid(row=0, column=col + 1, padx=(6, 16))
        return box

    typ = tk.StringVar(value=type_label(str(flt.get("type") or "全部")))
    typ_combo = field(0, "卡种", typ, 11, ["全部"], "readonly")
    star_var = tk.StringVar(value=str(flt.get("stars") or "全部"))
    field(2, "星级", star_var, 5, ["全部", "1★", "2★", "3★", "4★", "5★"], "readonly")
    pos_var = tk.StringVar(value=str(flt.get("position") or "全部"))
    pos_combo = field(4, "位置", pos_var, 5, ["全部"], "readonly")
    club_var = tk.StringVar(value=str(flt.get("club") or ""))
    club_combo = field(6, "俱乐部", club_var, 22, [""])
    nation_var = tk.StringVar(value=str(flt.get("nation") or ""))
    nation_combo = field(8, "国家队", nation_var, 15, [""])
    ttk.Label(bar2, text="队名支持中英/别名", style="Muted.TLabel").grid(row=0, column=10, sticky="w")

    # ---- 主体：表格（可伸缩） | 预览栏（固定宽度） ----
    body = ttk.Frame(root, padding=(12, 0, 12, 0))
    body.grid(row=1, column=0, sticky="nsew")
    body.columnconfigure(0, weight=1)
    body.columnconfigure(1, minsize=288)
    body.rowconfigure(0, weight=1)

    table = ttk.Frame(body, style="Panel.TFrame")
    table.grid(row=0, column=0, sticky="nsew")
    cols = ("card_id", "name", "position", "type", "club", "nation", "design_code", "title", "date",
            "ovr", "stars", "owned", "ref", "edit", "limit")
    # 只改显示顺序，cols 的数据顺序不变
    shown_cols = ("name", "ovr", "stars", "position", "club", "nation", "type", "owned", "ref",
                  "edit", "limit", "title", "date", "design_code", "card_id")
    tv = ttk.Treeview(table, columns=cols, displaycolumns=shown_cols, show="headings",
                      height=10, selectmode="extended")
    heads = {"card_id": "卡号", "name": "球员", "position": "位置", "type": "卡种",
             "club": "俱乐部", "nation": "国家队", "design_code": "设计码", "title": "设计",
             "date": "上线", "ovr": "OVR", "stars": "星级", "owned": "拥有", "ref": "数据",
             "edit": "改", "limit": "上限"}
    widths = {"card_id": 150, "name": 150, "position": 62, "type": 76, "club": 130,
              "nation": 100, "design_code": 80, "title": 160, "date": 90, "ovr": 64,
              "stars": 84, "owned": 62, "ref": 62, "edit": 56, "limit": 62}
    centered = {"position", "ovr", "stars", "owned", "ref", "edit", "limit"}
    saved_widths = (cfg.get("columns") or {}) if cfg.get("ui") == UI_VERSION else {}
    for c in cols:
        anchor = "center" if c in centered else "w"
        tv.heading(c, text=heads[c], anchor=anchor, command=lambda c=c: sort_by(c))
        tv.column(c, width=int(saved_widths.get(c) or widths[c]), minwidth=40, anchor=anchor,
                  stretch=c in ("name", "club", "title"))
    # 行样式：斑马纹 + 按状态着色（先创建的标签优先：冲突 > 仓库 > 已拥有）
    tv.tag_configure("conflict", foreground=C["danger"])
    tv.tag_configure("stored", foreground=C["warn"])
    tv.tag_configure("owned", foreground=C["muted"])
    tv.tag_configure("odd", background=C["zebra"])
    vsb = ttk.Scrollbar(table, orient="vertical", command=tv.yview)
    hsb = ttk.Scrollbar(table, orient="horizontal", command=tv.xview)
    tv.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
    tv.grid(row=0, column=0, sticky="nsew")
    vsb.grid(row=0, column=1, sticky="ns")
    hsb.grid(row=1, column=0, sticky="ew")
    table.rowconfigure(0, weight=1)
    table.columnconfigure(0, weight=1)
    empty_lbl = ttk.Label(table, style="PanelMuted.TLabel", justify="center")

    side = ttk.Frame(body, style="Panel.TFrame", padding=(12, 10), width=276)
    side.grid(row=0, column=1, sticky="nse", padx=(12, 0))
    side.grid_propagate(False)
    side.columnconfigure(0, weight=1)
    title_lbl = ttk.Label(side, text="未选择卡片", style="PanelTitle.TLabel",
                          wraplength=250, justify="center", anchor="center")
    title_lbl.grid(row=0, column=0, sticky="ew")
    sub_lbl = ttk.Label(side, text="", style="PanelMuted.TLabel", anchor="center")
    sub_lbl.grid(row=1, column=0, sticky="ew")
    prev_lbl = ttk.Label(side, text="", style="PanelMuted.TLabel", anchor="center",
                         compound="center", justify="center")
    prev_lbl.grid(row=2, column=0, pady=6)
    wait_lbl = ttk.Label(side, text="", style="PanelWarn.TLabel", wraplength=250, justify="left")
    wait_lbl.grid(row=3, column=0, sticky="w")
    wait_lbl.grid_remove()
    # 渲染/导出状态（v1.9.1 用户要求从窗口左下角挪到预览图下方）
    render_lbl = ttk.Label(side, text="", style="PanelMuted.TLabel", wraplength=250,
                           justify="left", anchor="w")
    render_lbl.grid(row=4, column=0, sticky="ew")
    info = ttk.Frame(side, style="Panel.TFrame")
    info.grid(row=5, column=0, sticky="ew")
    info.columnconfigure(1, weight=1)
    info.columnconfigure(3, weight=1)
    info_vals = {}
    # (字段, 标题, 行, 起始列, 值占几列)
    for key, text, row_no, col_no, span in (
            ("club", "俱乐部", 0, 0, 3), ("nation", "国家队", 1, 0, 3),
            ("position", "位置", 2, 0, 1), ("ovr", "OVR", 2, 2, 1),
            ("type", "卡种", 3, 0, 1), ("limit", "上限", 3, 2, 1),
            ("title", "设计", 4, 0, 3), ("design_code", "设计码", 5, 0, 1),
            ("date", "上线", 5, 2, 1), ("card_id", "卡号", 6, 0, 3)):
        ttk.Label(info, text=text, style="PanelMuted.TLabel").grid(
            row=row_no, column=col_no, sticky="nw", padx=(0, 8))
        val = ttk.Label(info, text="", style="Panel.TLabel", justify="left",
                        wraplength=185 if span > 1 else 90)
        val.grid(row=row_no, column=col_no + 1, columnspan=span, sticky="nw")
        info_vals[key] = val
    info.grid_remove()

    # 预览精度：高 = 换卡面工具那套（真实底纹/卡框/队徽，首次 3~9 秒）；低 = 单张原画 + 卡框（快）
    quality_high = tk.BooleanVar(value=str(cfg.get("preview_quality") or "high") == "high")
    ttk.Checkbutton(side, text="高精度模拟（真实底纹/队徽，较慢）", variable=quality_high,
                    style="Chip.TCheckbutton").grid(row=6, column=0, sticky="w", pady=(8, 0))
    # 动态背景：只有高精度才有底座可叠动效，所以低精度时必须置灰
    anim_bg = tk.BooleanVar(value=bool(cfg.get("preview_anim", False)))
    anim_chk = ttk.Checkbutton(side, text="动态背景（仅高精度）", variable=anim_bg,
                               style="Chip.TCheckbutton")
    anim_chk.grid(row=7, column=0, sticky="w", pady=(6, 0))
    if not quality_high.get():
        anim_chk.state(["disabled"])

    # ---- 底部：操作栏 + 状态栏 ----
    actions = ttk.Frame(root, padding=(12, 10, 12, 6))
    actions.grid(row=2, column=0, sticky="ew")
    actions.columnconfigure(5, weight=1)
    add_btn = ttk.Button(actions, text="加入选中", style="Accent.TButton", width=14)
    add_btn.grid(row=0, column=0)
    addmax_btn = ttk.Button(actions, text="加入并一键满级")
    addmax_btn.grid(row=0, column=1, padx=(8, 0))
    club_btn = ttk.Button(actions, text="加入并改俱乐部…")
    club_btn.grid(row=0, column=2, padx=(8, 0))
    payload_btn = ttk.Button(actions, text="查看 payload")
    payload_btn.grid(row=0, column=3, padx=(8, 0))
    sel_lbl = ttk.Label(actions, text="未选择", style="Muted.TLabel")
    sel_lbl.grid(row=0, column=4, padx=(14, 0))
    game_lbl = ttk.Label(actions, text="", style="Danger.TLabel", wraplength=260, justify="right")
    game_lbl.grid(row=0, column=5, sticky="e", padx=12)
    manage_btn = ttk.Button(actions, text="管理加卡记录")
    manage_btn.grid(row=0, column=6)
    more_btn = ttk.Menubutton(actions, text="更多", width=5)
    more_btn.grid(row=0, column=7, padx=(8, 0))

    statusbar = ttk.Frame(root, padding=(12, 0, 12, 8))
    statusbar.grid(row=3, column=0, sticky="ew")
    statusbar.columnconfigure(0, weight=1)
    # 状态文字过长时优先截断自己，不挤右侧快捷键提示
    status = ttk.Label(statusbar, text="", style="Muted.TLabel", anchor="w", width=1)
    status.grid(row=0, column=0, sticky="ew")
    ttk.Label(statusbar, text="双击/回车 加卡 · 拖动连选 · Ctrl+A 全选 · Ctrl+F 搜索",
              style="Muted.TLabel").grid(row=0, column=1, sticky="e", padx=(12, 0))
    if (map_state or {}).get("fallback"):
        ttk.Label(statusbar, text="正在使用旧表", style="Danger.TLabel").grid(
            row=0, column=2, sticky="e", padx=(12, 0))

    rows = []
    ui_lock = {"busy": False}      # 重建下拉值时不触发 apply_filter，避免一次操作跑好几遍
    pool_stat = {"team": 0, "store": 0, "custom_owned": 0, "custom_total": 0}
    edit_map = {}                  # 卡号 -> 改队记录（外部 club-edits.json）
    row_index = {}                 # 卡号 -> load_rows() 的原始行（高精度预览直接用它，不再查库）

    def source_rows():
        """当前「数据源」下的行：原版 = 官方目录卡（catalogue），自制 = 工坊个人球员记录。"""
        want_custom = src_var.get() == "自制"
        return [r for r in rows if (r["origin"] == "custom") == want_custom]

    def refresh_stats():
        """全库持有数（在队/仓库）+ 自制池的 已有/总数（都已扣掉隐藏名单）。"""
        team, store = ownership_counts()
        custom = [r for r in rows if r["origin"] == "custom"]
        pool_stat.update({"team": team, "store": store,
                          "custom_total": len(custom),
                          "custom_owned": sum(1 for r in custom if r["owned"] or r.get("stored"))})

    def refresh(*_):
        nonlocal rows
        status.configure(text="加载模板池…")
        root.update_idletasks()
        _t = time.time()
        rows = load_rows()
        edit_map.clear()
        edit_map.update(edited_index())
        row_index.clear()
        row_index.update({str(r["card_id"]): r for r in rows})
        refresh_stats()
        log("load_rows %.2fs (%d 行)" % (time.time() - _t, len(rows)))
        rebuild_choices()
        apply_filter()

    def rebuild_choices():
        ui_lock["busy"] = True
        try:
            # 自制卡没有「官方数据」这一说，切到自制时把这个开关灰掉
            ref_chk.state(["disabled"] if src_var.get() == "自制" else ["!disabled"])
            fill_type_values()
            fill_position_values()
            fill_team_values()
        finally:
            ui_lock["busy"] = False

    def fill_type_values():
        present = {type_label(r["type"]) for r in source_rows() if r["type"]}
        # 固定顺序（普通/传奇/周精选…），剩下的未知卡种排在后面按名字排
        ordered = [x for x in TYPE_ORDER if x in present]
        rest = sorted(present - set(ordered))
        values = ["全部"] + ordered + rest
        typ_combo["values"] = values
        if typ.get() not in values:
            typ.set("全部")

    def fill_position_values():
        present = {r["position"] for r in source_rows()}
        values = ["全部"] + [p for p in positions() if p in present]
        pos_combo["values"] = values
        if pos_var.get() not in values:
            pos_var.set("全部")

    def fill_team_values():
        zh = lang_zh.get()

        def values_of(kind, key_field):
            labels = {team_label(kind, r[key_field], zh) for r in source_rows()}
            head = [""]
            if EMPTY_LABEL in labels:
                head.append(EMPTY_LABEL)
                labels.discard(EMPTY_LABEL)
            return head + _sorted_labels(labels)

        club_combo["values"] = values_of("club", "club_key")
        nation_combo["values"] = values_of("nation", "nation_key")

    def on_source_change(*_):
        """数据源切换：只重算下拉与列表，不重读存档。"""
        rebuild_choices()
        apply_filter()
        if src_var.get() == "自制":
            status.configure(text="自制卡 %d 张：来自存档 managed_cards 的工坊个人球员记录"
                                  "（published-record），加卡沿用其工坊 payload"
                             % len(source_rows()))

    def relabel(*_):
        """切换 中文名/原生英文名：只重排列表，不重新读存档。"""
        keep = {tv.item(i, "values")[0] for i in tv.selection()}
        fill_team_values()
        apply_filter()
        restored = [i for i in tv.get_children() if tv.item(i, "values")[0] in keep]
        if restored:
            tv.selection_set(restored)
        status.configure(text="显示语言：%s（切换只影响显示，搜索中英文都能用）"
                         % ("中文名" if lang_zh.get() else "原生英文名"))

    matched = []
    CHUNK = 3000
    sort_cfg = cfg.get("sort") if isinstance(cfg.get("sort"), dict) else {}
    # v1.9.1：默认排序改成「卡号从大到小」（新卡在前）。老 settings.json 里存的还是旧默认（OVR），
    # 所以加一个一次性迁移标记 `default_sort`：没有这个标记就忽略旧 sort，切到卡号降序一次；
    # 之后用户自己点列头的结果会被正常保存（标记也一起存）。
    if cfg.get("default_sort") != "card_id_desc":
        sort_cfg = {}
    sort_state = {"col": str(sort_cfg.get("col") or "card_id"),
                  "desc": bool(sort_cfg.get("desc", True))}

    def sort_value(r, c):
        if c == "ovr":
            return int(r.get("ovr") or 0)
        if c == "limit":
            return int(r.get("level_limit") or 0)
        if c == "card_id":
            return int(r["card_id"])
        if c == "stars":
            return int(r.get("stars") or 0)
        if c == "owned":
            if r.get("stored"):
                return 1
            return 2 if r.get("owned") else 0
        if c == "ref":
            if r.get("origin") == "custom":
                return "自制"
            if r.get("conflict"):
                return "冲突"
            return "官方" if r.get("has_ref") else "模板"
        if c == "edit":
            return 1 if r["card_id"] in edit_map else 0
        if c == "design_code":
            # "0501 / 257" 必须按数值比，字符串比会得出「4 > 398」（只比首位）
            return core.design_sort_key(r.get("design_code"))
        if c == "type":
            return type_label(r["type"]).casefold()
        if c == "club":
            return team_label("club", r["club_key"], lang_zh.get()).casefold()
        if c == "nation":
            return team_label("nation", r["nation_key"], lang_zh.get()).casefold()
        return str(r.get(c) or "").casefold()

    def sort_by(c):
        """点列头排序：同列再点切换升/降序；文本列默认升序，数值列默认降序。"""
        if sort_state["col"] == c:
            sort_state["desc"] = not sort_state["desc"]
        else:
            sort_state["col"] = c
            sort_state["desc"] = c in ("ovr", "limit", "stars", "owned", "card_id")
        apply_filter()

    def heading_text(c):
        if c == sort_state["col"]:
            return heads[c] + (" ▼" if sort_state["desc"] else " ▲")
        return heads[c]

    def update_headings():
        for c in cols:
            tv.heading(c, text=heading_text(c))

    def current_settings():
        return {
            "ui": UI_VERSION,
            "geometry": root.geometry(),
            "lang_zh": bool(lang_zh.get()),
            "preview_quality": "high" if quality_high.get() else "low",
            "preview_anim": bool(anim_bg.get()),
            "filters": {"search": q.get(), "type": typ.get(), "stars": star_var.get(),
                        "position": pos_var.get(), "source": src_var.get(),
                        "club": club_var.get(), "nation": nation_var.get(),
                        "only_new": bool(only_new.get()), "only_ref": bool(only_ref.get())},
            "columns": {c: int(tv.column(c, "width")) for c in cols},
            "sort": dict(sort_state),
            "default_sort": "card_id_desc",
        }

    save_job = {"id": None}

    def schedule_save(*_):
        if save_job["id"]:
            root.after_cancel(save_job["id"])
        save_job["id"] = root.after(800, lambda: save_settings(current_settings()))

    def on_close():
        save_settings(current_settings())
        root.destroy()
        os._exit(0)     # 直接结束进程，避免后台线程把 pythonw 留在系统里继续握着存档

    root.protocol("WM_DELETE_WINDOW", on_close)

    filter_job = {"id": None}

    def filter_soon(*_):
        if ui_lock["busy"]:
            return
        if filter_job["id"]:
            root.after_cancel(filter_job["id"])
        filter_job["id"] = root.after(180, apply_filter)

    def apply_filter(*_):
        if ui_lock["busy"]:
            return
        if filter_job["id"]:
            root.after_cancel(filter_job["id"])
            filter_job["id"] = None
        kws = [w.lower() for w in q.get().split() if w.strip()]
        t = typ.get()
        want_custom = src_var.get() == "自制"
        club_hits = match_clubs(club_var.get())
        nation_hits = match_nations(nation_var.get())
        star_pick = star_var.get()
        want_stars = int(star_pick[0]) if star_pick and star_pick[0].isdigit() else None
        pos_pick = pos_var.get()
        matched.clear()
        for r in rows:
            if (r["origin"] == "custom") != want_custom:
                continue
            if only_new.get() and (r["owned"] or r.get("stored")):
                continue
            if only_ref.get() and not want_custom and not r["has_ref"]:
                continue
            if t != "全部" and type_label(r["type"]) != t:
                continue
            if pos_pick and pos_pick != "全部" and r["position"] != pos_pick:
                continue
            if club_hits is not None and r["club_key"] not in club_hits:
                continue
            if nation_hits is not None and r["nation_key"] not in nation_hits:
                continue
            if want_stars is not None and r["stars"] != want_stars:
                continue
            hay = " ".join((r["card_id"], r["name"], r["title"], r["design_code"],
                            r["type"], type_label(r["type"]))).lower()
            if kws and not all(w in hay for w in kws):
                continue
            matched.append(r)
        matched.sort(key=lambda r: sort_value(r, sort_state["col"]), reverse=sort_state["desc"])
        update_headings()
        schedule_save()
        tv.delete(*tv.get_children())
        update_actions()
        if matched:
            empty_lbl.place_forget()
        else:
            empty_lbl.configure(text="没有匹配的卡\n试试「重置筛选」" +
                                ("，或关掉「只看未拥有」" if only_new.get() else ""))
            empty_lbl.place(relx=0.5, rely=0.45, anchor="center")
        _load_more.token = getattr(_load_more, "token", 0) + 1
        token = _load_more.token
        status.configure(text="匹配 %d 张，加载中…" % len(matched))
        _load_more(FIRST_BATCH, CHUNK, token)

    def _load_more(first_batch, chunk, token):
        """首批 immediate 行数，之后每批 chunk 行；用 after 保持界面刷新、不阻塞。
        token 变化说明筛选已改变，旧加载链自动停止。"""
        if token != getattr(_load_more, "token", 0):
            return
        if not hasattr(_load_more, "t0"):
            _load_more.t0 = time.time()
        shown = len(tv.get_children())
        n = first_batch if shown == 0 else chunk
        batch = matched[shown:shown + n]
        _insert_rows(batch)
        shown += len(batch)
        if shown < len(matched):
            if not AUTO_LOAD:
                status.configure(text="显示 %d / 匹配 %d（自动加载已暂停，改搜索/筛选会重新加载）"
                                 % (shown, len(matched)))
                return
            status.configure(text="显示 %d / 匹配 %d（%s池 %d 张）…"
                             % (shown, len(matched), src_var.get(), len(source_rows())))
            root.after(30, lambda: _load_more(first_batch, chunk, token))
        else:
            elapsed = time.time() - getattr(_load_more, "t0", time.time())
            if hasattr(_load_more, "t0"):
                del _load_more.t0
            log("列表插入 %d 行 %.2fs" % (shown, elapsed))
            status.configure(
                text="显示 %d 张 · 球员 %d 位 · 仓库 %d 位 · 自制池 %d/%d · %.1fs"
                     % (shown, pool_stat["team"], pool_stat["store"],
                        pool_stat["custom_owned"], pool_stat["custom_total"], elapsed))
            update_preview()

    def _row_values(r):
        zh = lang_zh.get()
        if r.get("origin") == "custom":
            data_tag = "自制"
        else:
            data_tag = "冲突" if r.get("conflict") else ("官方" if r["has_ref"] else "模板")
        if r.get("stored"):
            own_tag = "仓库"        # 游戏内「解约」= 进仓库，仍然算持有
        elif r["owned"]:
            own_tag = "是"
        else:
            own_tag = ""
        return (r["card_id"], r["name"] or "（未知）", r["position"], type_label(r["type"]),
                team_label("club", r["club_key"], zh), team_label("nation", r["nation_key"], zh),
                r["design_code"], r["title"], r["date"],
                r["ovr"] if r["ovr"] not in ("", None) else "—",
                "★" * int(r["stars"]) if r["stars"] else "—", own_tag,
                data_tag,
                "俱乐部" if r["card_id"] in edit_map else "",
                r.get("level_limit") or "")

    def _insert_rows(batch):
        start = len(tv.get_children())
        for n, r in enumerate(batch, start):
            tags = ["odd"] if n % 2 else []
            if r.get("stored"):
                tags.append("stored")
            elif r["owned"]:
                tags.append("owned")
            if r.get("conflict") and r.get("origin") != "custom":
                tags.append("conflict")
            tv.insert("", "end", values=_row_values(r), tags=tags)

    def render_chunk(*_):
        """兼容旧引用：立即补齐剩余行。"""
        _insert_rows(matched[len(tv.get_children()):])

    # ---- 预览栏 ----
    shown = {"img": None, "cid": None}

    def blank_card():
        from PIL import Image, ImageDraw
        img = Image.new("RGB", (240, 340), C["panel"])
        ImageDraw.Draw(img).rounded_rectangle((1, 1, 238, 338), radius=14,
                                              fill=C["zebra"], outline=C["border"], width=2)
        return img

    placeholder = tk.PhotoImage(data=_png_bytes_of(blank_card()))

    def preview_scale(img):
        """预览栏里这张卡要缩放多少（按剩余高度夹住，最小 0.5）。"""
        used = sum(w.winfo_reqheight() for w in (title_lbl, sub_lbl, wait_lbl, render_lbl, info)
                   if w.winfo_manager())
        room = side.winfo_height() - used - 36
        scale = min(1.0, 250.0 / img.width)
        if side.winfo_height() > 1:
            scale = min(scale, max(0.5, room / float(img.height)))
        return scale

    def paint_preview(*_, photo=None):
        """按预览栏剩余高度缩放卡面，小窗口下信息区不被截掉。
        `photo=` 时直接贴现成的 PhotoImage（动效逐帧用，省掉每帧 PNG 编码 ~12 ms）。"""
        if photo is not None:
            prev_lbl.configure(image=photo, text="")
            prev_lbl.image = photo
            return
        img = shown["img"]
        if img is None:
            return
        scale = preview_scale(img)
        if scale < 0.999:
            img = img.resize((int(img.width * scale), int(img.height * scale)))
        photo = tk.PhotoImage(data=_png_bytes(img))
        prev_lbl.configure(image=photo, text="")
        prev_lbl.image = photo

    side.bind("<Configure>", paint_preview)

    def set_wait(text=""):
        wait_lbl.configure(text=text)
        if text:
            wait_lbl.grid()
        else:
            wait_lbl.grid_remove()
        root.after_idle(paint_preview)

    def set_render(text=""):
        """渲染/导出状态：显示在**预览图下方**（v1.9.1 用户要求；以前在窗口左下角的状态栏）。"""
        render_lbl.configure(text=text or "")
        if text:
            render_lbl.grid()
        else:
            render_lbl.grid_remove()
        root.after_idle(paint_preview)

    def clear_preview():
        shown.update(img=None, cid=None)
        prev_lbl.configure(image=placeholder, text="选择一张卡\n查看预览")
        prev_lbl.image = placeholder
        title_lbl.configure(text="未选择卡片")
        sub_lbl.configure(text="")
        info.grid_remove()
        set_wait()
        set_render()

    def update_preview(*_):
        stop_anim()
        set_render()          # 换卡先清掉上一张的渲染状态（现在它显示在预览图下方）
        sel = tv.selection()
        if not sel:
            clear_preview()
            return
        vals = dict(zip(tv["columns"], tv.item(sel[-1], "values")))
        cid = vals.get("card_id", "")
        name = vals.get("name", "")
        if name == "（未知）":
            name = ""
        has_ref = vals.get("ref") == "官方"
        is_custom = vals.get("ref") == "自制"
        row = {"card_id": cid, "name": name, "position": vals.get("position", ""),
               "type": TYPE_FULL.get(vals.get("type", ""), vals.get("type", "")), "club": vals.get("club", ""),
               "nation": vals.get("nation", ""),
               "design_code": vals.get("design_code", ""), "title": vals.get("title", ""),
               "date": vals.get("date", ""), "ovr": vals.get("ovr", ""),
               "stars": str(vals.get("stars") or "").count("★"),
               "level_limit": vals.get("limit", "")}
        shown["cid"] = cid
        for key, lbl in info_vals.items():
            value = row["level_limit"] if key == "limit" else row.get(key)
            lbl.configure(text=str(value) if value not in ("", None) else "—")
        info.grid()
        title_lbl.configure(text=(name or "（未知球员）")[:22])
        stars_text = "★" * row["stars"]
        set_wait()

        def caption(kind):
            sub_lbl.configure(text=" · ".join(x for x in (stars_text, kind) if x))

        # 官方卡：cue4parse 导原画；自制卡：立绘在工坊容器里，读它（见 workshop_art.py）
        resource = art_resource(cid, has_ref)

        # 高精度：换卡面工具那套（真实底纹 + 人物 + 卡框/队徽）。结果缓存 <卡号>_full.png
        # 2026-11-29：自制卡也走高精度（工坊立绘抠白后当人物层 / 整卡面当 f01，见 custom_card_layers）
        if resource and quality_high.get():
            full = full_cache_path(resource)
            if full.is_file() and not _png_is_black(full):
                show_rendered(full, caption, "高精度模拟")
                if anim_bg.get():
                    start_anim(cid, row_index.get(str(cid)))
                return
            low = art_cache_path(resource)
            if low.is_file() and not _png_is_black(low):
                show_art(low, row, caption, "官方原画")
            else:
                caption("模拟卡面")
                show_simulated(row)
            if anim_bg.get():
                # 只有动效时不必再单独合成静态图：第 0 帧就是静态高精度（省一遍 5~7 秒的底纹/人物合成）
                start_anim(cid, row_index.get(str(cid)))
                return
            ticket = getattr(update_preview, "_ticket", 0) + 1
            update_preview._ticket = ticket
            if getattr(update_preview, "_busy", False):
                core.cancel_preview_bundle()   # 插队：旧卡的高精度导出直接杀掉，不再"等上一张"
            update_preview._busy = True
            set_wait("⏳ 正在合成高精度卡面（首次约 5 秒）…")
            set_render(text="正在合成高精度卡面…")

            def work_high():
                path = err = None
                try:
                    path = render_preview_card(cid, row_index.get(str(cid)))
                except Exception as e:
                    err = e

                def done_high():
                    if getattr(update_preview, "_ticket", 0) != ticket:
                        return                     # 已有更新的选中接管，别清掉别人的忙标记
                    update_preview._busy = False
                    if shown["cid"] != cid:
                        update_preview()
                        return
                    if err is not None and err.__class__.__name__ == "BundleCancelled":
                        return                     # 被主动取消的一次，静默丢弃
                    if path:
                        show_rendered(path, caption, "高精度模拟")
                        set_render(text="高精度卡面已生成：%s" % path.name)
                        if anim_bg.get():
                            start_anim(cid, row_index.get(str(cid)))
                    else:
                        low2 = art_cache_path(resource)
                        if low2.is_file() and not _png_is_black(low2):
                            show_art(low2, row, caption, "官方原画")   # 退回低精度那张
                        set_wait("高精度不可用（保留低精度/模拟卡面）：%s" % str(err)[:60])
                        set_render(text="高精度合成失败：%s" % str(err)[:80])
                        log("高精度预览失败 %s：%s: %r" % (cid, type(err).__name__, err))
                root.after(0, done_high)

            import threading
            threading.Thread(target=work_high, daemon=True).start()
            return

        if resource:
            cached = art_cache_path(resource)
            if cached.is_file():
                if _png_is_black(cached):
                    try:
                        cached.unlink()   # 旧版选择器留下的黑底缓存，删掉重导
                    except OSError:
                        pass
                else:
                    show_art(cached, row, caption, "工坊卡面" if is_custom else "官方原画")
                    return
        # 没有缓存：先显示模拟卡面 + 等待提示，后台取真实卡面
        caption("模拟卡面")
        show_simulated(row)
        if not (is_custom or resource):
            return
        if getattr(update_preview, "_busy", False):
            set_wait("⏳ 等上一张卡面处理完…")
            return
        ticket = getattr(update_preview, "_ticket", 0) + 1
        update_preview._ticket = ticket
        update_preview._busy = True
        if is_custom:
            set_wait("⏳ 正在从工坊容器读卡面…")
        else:
            set_wait("⏳ 正在导出官方原画（约 2 秒）…")
            set_render(text="正在导出官方原画…")

        def work():
            path = err = None
            try:
                if is_custom:
                    try:
                        path = export_workshop_art(cid)      # 直读容器快照（开发机才有，快）
                    except Exception:
                        path = export_custom_art(cid)        # 和官方卡同一条 cue4parse 链
                else:
                    path = export_official_art(resource)
            except Exception as e:
                err = e

            def done():
                if getattr(update_preview, "_ticket", 0) != ticket:
                    return                   # 已被更新的选中接管，别清掉别人的忙标记
                update_preview._busy = False
                if shown["cid"] != cid:      # 期间换了选中：丢弃旧结果，处理当前这张
                    update_preview()
                    return
                if path:
                    show_art(path, row, caption, "工坊卡面" if is_custom else "官方原画")
                    set_render(text="%s：%s" % ("工坊卡面已读取" if is_custom else "原画已导出",
                                                path.name))
                else:
                    set_wait()
                    set_render(text="%s：%s" % ("自制卡没有工坊立绘" if is_custom else "原画导出失败",
                                                str(err)[:80]))
            root.after(0, done)

        import threading
        threading.Thread(target=work, daemon=True).start()

    def show_art(path, row, caption, kind):
        try:
            shown["img"] = render_rendered_card(path, row)
            caption(kind)
            set_wait()
            paint_preview()
        except Exception as e:
            set_wait("卡面渲染失败：%s" % e)
            core.log("卡面渲染失败 %s：%s: %r" % (row.get("card_id", "?"), type(e).__name__, e))

    def show_rendered(path, caption, kind):
        """高精度图已经是画好的整张卡面（240×340），直接显示——不能再过一遍 decorate_card。"""
        try:
            from PIL import Image
            shown["img"] = Image.open(path).convert("RGBA")
            caption(kind)
            set_wait()
            paint_preview()
        except Exception as e:
            set_wait("卡面读取失败：%s" % e)

    # ---- 动态背景（只有高精度可选） ----
    anim = {"job": None, "frames": [], "i": 0, "cid": None, "on": False, "busy": False,
            "photos": {}}

    def stop_anim():
        if anim["job"]:
            try:
                root.after_cancel(anim["job"])
            except Exception:
                pass
        anim.update(job=None, frames=[], i=0, on=False, cid=None, photos={})

    def anim_tick():
        if not anim["on"] or not anim["frames"] or shown["cid"] != anim["cid"]:
            return
        from PIL import Image
        idx = anim["i"] % len(anim["frames"])
        frame = anim["frames"][idx]
        scale = preview_scale(frame)
        key = (round(scale, 3), idx)
        photo = anim["photos"].get(key)
        if photo is None:
            im = frame
            if scale < 0.999:
                im = frame.resize((max(1, int(frame.width * scale)),
                                   max(1, int(frame.height * scale))), Image.LANCZOS)
            photo = tk.PhotoImage(data=_png_bytes_of(im))
            if len(anim["photos"]) > 160:       # 缩放变了就整批重建，别无限长
                anim["photos"].clear()
            anim["photos"][key] = photo
        prev_lbl.configure(image=photo, text="")
        prev_lbl.image = photo
        anim["i"] += 1
        anim["job"] = root.after(66, anim_tick)      # 15 fps（和游戏动效一致）

    def start_anim(cid, row=None):
        stop_anim()
        anim.update(cid=cid, on=True, photos={}, frames=[], i=0)
        if anim["busy"]:
            return
        anim["busy"] = True
        set_wait("⏳ 正在合成动态背景…")
        set_render(text="正在合成动态背景…")

        def work():
            got = err = None
            try:
                got = anim_background_frames(cid, row)
            except Exception as e:
                err = e

            def done():
                anim["busy"] = False
                if not anim["on"] or shown["cid"] != cid:
                    return
                if not got:
                    stop_anim()
                    set_wait("动态背景不可用：%s" % str(err)[:70])
                    set_render(text="动态背景不可用：%s" % str(err)[:80])
                    log("动态背景失败 %s：%s: %r" % (cid, type(err).__name__, err))
                    # 退回静态高精度，别让这张卡只剩低精度/模拟图
                    import threading

                    def fallback():
                        path2 = None
                        try:
                            path2 = render_preview_card(cid, row)
                        except Exception:
                            path2 = None

                        def fb_done():
                            if not path2 or shown["cid"] != cid:
                                return
                            show_rendered(path2, lambda k: None, "")
                            st = ("★" * int((row or {}).get("stars") or 0)) if row else ""
                            sub_lbl.configure(text=" · ".join(x for x in (st, "高精度模拟") if x))
                            set_render(text="已退回静态高精度：%s" % path2.name)
                        root.after(0, fb_done)
                    threading.Thread(target=fallback, daemon=True).start()
                    return
                frames, layer, mode = got
                anim["frames"] = frames
                anim["i"] = 0
                set_wait()
                stars = ("★" * int((row or {}).get("stars") or 0)) if row else ""
                sub_lbl.configure(text=" · ".join(x for x in (stars, "高精度模拟 · 动态") if x))
                set_render(text="动态背景 %s · %s · %d 帧" % (layer, mode, len(frames)))
                anim_tick()
            root.after(0, done)

        import threading
        threading.Thread(target=work, daemon=True).start()

    def on_quality_toggle(*_):
        schedule_save()
        if quality_high.get():
            anim_chk.state(["!disabled"])
        else:
            anim_chk.state(["disabled"])
            if anim_bg.get():
                anim_bg.set(False)      # 触发 on_anim_toggle：停动效、回低精度静态图
                return
        update_preview()

    def on_anim_toggle(*_):
        schedule_save()
        cid = shown["cid"]
        if anim_bg.get() and quality_high.get() and cid:
            start_anim(cid, row_index.get(str(cid)))
        else:
            stop_anim()
            update_preview()

    quality_high.trace_add("write", on_quality_toggle)
    anim_bg.trace_add("write", on_anim_toggle)

    def show_simulated(row):
        try:
            cardface = _load_cardface()
            shown["img"] = _render_preview(cardface, row)
            paint_preview()
        except Exception as e:
            shown["img"] = None
            prev_lbl.configure(image=placeholder, text="预览失败")
            prev_lbl.image = placeholder
            set_wait("预览失败：%s" % e)

    def _png_bytes(img):
        return _png_bytes_of(img)

    # ---- 弹窗公共部分 ----
    def make_dialog(title, w, h):
        win = tk.Toplevel(root)
        win.title(title)
        win.configure(bg=C["bg"])
        x = root.winfo_rootx() + max(0, (root.winfo_width() - w) // 2)
        y = root.winfo_rooty() + max(0, (root.winfo_height() - h) // 3)
        win.geometry("%dx%d+%d+%d" % (w, h, x, y))
        win.transient(root)
        win.bind("<Escape>", lambda e: win.destroy())
        _ui_dark_titlebar(win)
        win.focus_set()
        return win

    def scrolled(parent, widget_cls, **kw):
        box = ttk.Frame(parent)
        box.columnconfigure(0, weight=1)
        box.rowconfigure(0, weight=1)
        w = widget_cls(box, **kw)
        bar_y = ttk.Scrollbar(box, orient="vertical", command=w.yview)
        w.configure(yscrollcommand=bar_y.set)
        w.grid(row=0, column=0, sticky="nsew")
        bar_y.grid(row=0, column=1, sticky="ns")
        return box, w

    def do_add_club():
        """加入选中卡，同时把俱乐部（+自动联赛）改成指定值；记录写进 club-edits.json。"""
        sel = tv.selection()
        if not sel:
            messagebox.showinfo("提示", "先选中要加的卡")
            return
        items = [dict(zip(cols, tv.item(i, "values"))) for i in sel]
        custom = [it for it in items if it.get("ref") == "自制"]
        if custom:
            messagebox.showinfo(
                "提示", "选中的卡里有 %d 张自制卡，暂不支持改俱乐部：\n"
                        "自制卡的卡面走工坊资源，改了归属卡面也不会跟着变。\n"
                        "请整批只选原版卡（数据源选「原版」）。" % len(custom))
            return
        ids = [it["card_id"] for it in items]
        reg = club_registry()
        labels = sorted({v["label_en"] for k, v in reg.items() if k != "0"})
        win = make_dialog("加入并改俱乐部（%d 张）" % len(ids), 780, 480)
        win.columnconfigure(0, weight=1)
        win.rowconfigure(2, weight=1)
        barz = ttk.Frame(win, padding=(12, 12, 12, 6))
        barz.grid(row=0, column=0, sticky="ew")
        ttk.Label(barz, text="新俱乐部").pack(side="left")
        pick = tk.StringVar()
        combo = ttk.Combobox(barz, textvariable=pick, values=labels, width=30)
        combo.pack(side="left", padx=6)
        ttk.Label(barz, text="英文队名，可模糊输入；联赛按该队多数联赛自动带",
                  style="Muted.TLabel").pack(side="left")
        note = ttk.Label(win, text="（先选一个俱乐部）", style="Warn.TLabel", padding=(12, 0, 12, 6))
        note.grid(row=1, column=0, sticky="w")
        box, tv3 = scrolled(win, ttk.Treeview, columns=("card_id", "name", "club", "league"),
                            show="headings", height=8)
        box.grid(row=2, column=0, sticky="nsew", padx=12)
        for c, h, w in (("card_id", "卡号", 140), ("name", "球员", 190),
                        ("club", "现俱乐部", 170), ("league", "现联赛", 210)):
            tv3.heading(c, text=h, anchor="w")
            tv3.column(c, width=w, anchor="w")
        key_of = {str(r["card_id"]): r["club_key"] for r in rows}
        for it in items:
            try:
                league = league_label(club_league(key_of.get(str(it["card_id"]))), bool(lang_zh.get()))
            except Exception:
                league = ""
            tv3.insert("", "end", values=(it["card_id"], it["name"], it["club"], league))
        bar3 = ttk.Frame(win, padding=12)
        bar3.grid(row=3, column=0, sticky="ew")
        combo.focus_set()

        def resolve():
            text = pick.get().strip()
            if not text:
                return None
            if text.isdigit() and text in reg:
                return text
            want = text.casefold()
            for k, v in reg.items():
                if k != "0" and v["label_en"].casefold() == want:
                    return k
            hits = match_clubs(text)
            if hits:
                hits = [h for h in hits if h != "0"]
                if hits:
                    return sorted(hits)[0]
            return None

        def preview(*_):
            k = resolve()
            if k:
                lg = club_league(k)
                note.configure(text="将改为：%s（id %s）· 联赛 %s" % (
                    reg[k]["label_zh"] if lang_zh.get() else reg[k]["label_en"], k,
                    league_label(lg, bool(lang_zh.get())) if lg else "查不到，保持原值"))
            else:
                note.configure(text="（先选一个俱乐部）")

        combo.bind("<<ComboboxSelected>>", preview)
        pick.trace_add("write", preview)

        def go():
            k = resolve()
            if not k:
                messagebox.showwarning("俱乐部", "先选一个能认出来的俱乐部", parent=win)
                return
            if not messagebox.askyesno(
                    "确认", "加入 %d 张卡，并把俱乐部改成「%s」？\n\n"
                            "会先自动备份。注意：撤销时这些卡会被**一起删掉**。" % (
                                len(ids), reg[k]["label_zh"]), parent=win):
                return
            try:
                added, skipped, missing, failed, bk = add_cards(ids, club_key=k)
            except Exception as e:
                messagebox.showerror("失败", str(e), parent=win)
                return
            msg = "已加入 %d 张（俱乐部 → %s）" % (len(added), reg[k]["label_zh"])
            if skipped:
                msg += "\n跳过（已拥有）%d 张" % len(skipped)
            if missing:
                msg += "\n跳过（模板池不存在）%d 张" % len(missing)
            if failed:
                msg += "\n失败 %d 张" % len(failed)
            if bk:
                msg += "\n备份：%s" % bk.name
            messagebox.showinfo("完成", msg, parent=win)
            win.destroy()
            refresh()

        ttk.Button(bar3, text="取消", command=win.destroy).pack(side="right")
        ttk.Button(bar3, text="确认加入并改俱乐部", command=go,
                   style="Accent.TButton").pack(side="right", padx=8)

    def do_revert_edits(pairs=None, label="全部"):
        """撤销改队：连卡一起删（备份 + 级联清理），并从 club-edits.json 移除。"""
        n = len(pairs) if pairs is not None else len(read_edits())
        if not n:
            messagebox.showinfo("提示", "没有改队记录")
            return
        if not messagebox.askyesno(
                "确认撤销改队",
                "撤销%s改队记录（%d 张卡），这些卡会被**一起删掉**：\n"
                "先自动备份，再级联清理阵容/比赛数据引用。" % (label, n)):
            return
        try:
            stats, bk, total, gone = revert_edits(pairs)
        except Exception as e:
            messagebox.showerror("失败", str(e))
            return
        msg = "已删除 %d 张卡（记录 %d 条，其中已不存在 %d）" % (stats["cards"], total, gone)
        extra = []
        if stats.get("careerplan"):
            extra.append("职业规划 %d 行" % stats["careerplan"])
        if stats.get("squads"):
            extra.append("阵容 %d 处" % stats["squads"])
        if stats.get("meta"):
            extra.append("比赛数据 %d 条" % stats["meta"])
        if stats.get("warehouse"):
            extra.append("仓库 %d 条" % stats["warehouse"])
        if extra:
            msg += "\n同时清理：" + "、".join(extra)
        if bk:
            msg += "\n备份：%s" % bk.name
        messagebox.showinfo("完成", msg)
        refresh()

    def do_add():
        sel = tv.selection()
        if not sel:
            messagebox.showinfo("提示", "先选一张或多张卡（单击 / 拖动 / Ctrl+A 全选）")
            return
        ids = [tv.item(i, "values")[0] for i in sel]
        if not messagebox.askyesno("确认加卡", "加入 %d 张卡到我的球队？\n（会先备份存档）" % len(ids)):
            return
        try:
            added, skipped, missing, failed, bk = add_cards(ids)
            msg = "已加入 %d 张（等级上限已写入）" % len(added)
            stored = {str(x) for x in warehouse_ids()}
            stored_in_sel = [i for i in ids if str(i) in stored]
            if skipped:
                msg += "\n跳过（已拥有）%d 张" % len(skipped)
                if stored_in_sel:
                    msg += "，其中 %d 张在仓库（游戏内解约过，仓库里的卡也算已拥有）" % len(stored_in_sel)
            if missing:
                msg += "\n跳过（模板池不存在）%d 张" % len(missing)
            if failed:
                msg += "\n失败 %d 张" % len(failed)
            if bk:
                msg += "\n备份：%s" % bk.name
            msg += "\n\n重启游戏后生效：等级 1 / 上限见列表「上限」列。"
            messagebox.showinfo("完成", msg)
            refresh()
        except Exception as e:
            messagebox.showerror("失败", str(e))

    def do_add_max_level():
        sel = tv.selection()
        if not sel:
            messagebox.showinfo("提示", "先选一张或多张卡（单击 / 拖动 / Ctrl+A 全选）")
            return
        ids = [tv.item(i, "values")[0] for i in sel]
        if not messagebox.askyesno(
                "确认加入并一键满级",
                "加入 %d 张卡并写到满级？\n（会先备份存档；没有满级预览数据的卡只加入、跳过满级）"
                % len(ids)):
            return
        try:
            added, skipped, missing, failed, bk = add_cards(ids)
            msg = "已加入 %d 张" % len(added)
            if skipped:
                msg += "\n跳过（已拥有）%d 张" % len(skipped)
            if missing:
                msg += "\n跳过（模板池不存在）%d 张" % len(missing)
            if failed:
                msg += "\n失败 %d 张" % len(failed)
            if bk:
                msg += "\n加卡前备份：%s" % bk.name
            if added:
                res = max_level_players(ids=[cid for cid, _ in added])
                msg += "\n已满级 %d 张" % len(res.get("changed") or [])
                bk2 = res.get("backup")
                if bk2:
                    msg += "\n满级前备份：%s" % bk2.name
                sk = res.get("skipped") or []
                if sk:
                    reasons = {}
                    for _cid, why in sk:
                        reasons[why] = reasons.get(why, 0) + 1
                    msg += "\n跳过满级 %d 张：%s" % (
                        len(sk), "、".join("%s×%d" % (k, v) for k, v in
                                          sorted(reasons.items(), key=lambda x: -x[1])[:5]))
            msg += "\n\n重启游戏后生效。"
            messagebox.showinfo("完成", msg)
            refresh()
        except Exception as e:
            messagebox.showerror("失败", str(e))

    def do_manage():
        win = make_dialog("已加卡记录（可多选删除）", 820, 520)
        win.columnconfigure(0, weight=1)
        win.rowconfigure(0, weight=1)
        cols2 = ("card_id", "serial", "name", "ovr", "batch", "state")
        box2, tv2 = scrolled(win, ttk.Treeview, columns=cols2, show="headings",
                             selectmode="extended", height=8)
        for c, h, w in (("card_id", "卡号", 150), ("serial", "serial", 70), ("name", "球员", 200),
                        ("ovr", "OVR", 50), ("batch", "批次", 90), ("state", "状态", 80)):
            tv2.heading(c, text=h, anchor="w")
            tv2.column(c, width=w, anchor="w")
        box2.grid(row=0, column=0, sticky="nsew", padx=12, pady=(12, 8))
        batch_of = {}

        def reload2():
            tv2.delete(*tv2.get_children())
            batch_of.clear()
            recs = added_records()
            stored = warehouse_ids()
            edits = edited_index()
            for cid, serial, nm, ovr, broken, acq in recs:
                tags = []
                if broken:
                    tags.append("需补全")
                if cid in stored:
                    tags.append("仓库")
                if cid in edits:
                    tags.append("改队")
                item = tv2.insert("", "end", values=(cid, serial, nm or "（未知）", ovr,
                                                     batch_label(acq), "、".join(tags)))
                batch_of[item] = acq
            broken_n = sum(1 for r in recs if r[4])
            stored_n = sum(1 for r in recs if r[0] in stored)
            if broken_n:
                note.configure(text="「需补全」= 旧版加的卡缺成长基准/名字（等级上限是照抄参考集的），"
                                    "进游戏会显示 1/1、无成长。点下方按钮按模板补字段（等级、出场数据保留；"
                                    "合法上限不会被改大）。")
                note.grid()
                repair_btn.configure(text="补全旧卡字段（%d）" % broken_n)
                repair_btn.pack(side="left", padx=6)
            else:
                note.grid_remove()
                repair_btn.pack_forget()
            if stored_n:
                status.configure(text="其中 %d 张在仓库（游戏内解约过）—— 删除前建议先想清楚要不要保留" % stored_n)

        def stats_msg(stats, bk):
            msg = "已删除 %d 张卡" % stats["cards"]
            extra = []
            if stats.get("careerplan"):
                extra.append("职业规划 %d 行" % stats["careerplan"])
            if stats.get("squads"):
                extra.append("阵容里移除 %d 处" % stats["squads"])
            if stats.get("meta"):
                extra.append("比赛数据引用 %d 条" % stats["meta"])
            if stats.get("warehouse"):
                extra.append("仓库记录 %d 条" % stats["warehouse"])
            if extra:
                msg += "\n同时清理：" + "、".join(extra)
            if bk is not None:
                msg += "\n备份：%s" % bk.name
            return msg

        def del_sel():
            sel2 = tv2.selection()
            if not sel2:
                messagebox.showinfo("提示", "先选中要删除的记录")
                return
            pairs = [(tv2.item(i, "values")[0], tv2.item(i, "values")[1]) for i in sel2]
            if not messagebox.askyesno("确认删除",
                                       "删除选中的 %d 张加卡记录？\n"
                                       "（会先备份存档；阵容/比赛数据里的引用一并清理，不动原生卡）"
                                       % len(pairs)):
                return
            try:
                stats, bk = remove_added(pairs)
                messagebox.showinfo("完成", stats_msg(stats, bk))
                reload2()
                refresh()
            except Exception as e:
                messagebox.showerror("失败", str(e))

        def repair_old():
            if not messagebox.askyesno("确认补全",
                                       "给旧版加的卡补齐等级上限 / 成长基准 / 名字？\n"
                                       "（先备份存档；等级、出场数据保留）"):
                return
            try:
                fixed, checked = repair_added()
                messagebox.showinfo("完成", "检查 %d 张，补全 %d 张\n重启游戏后生效。" % (checked, fixed))
                reload2()
                refresh()
            except Exception as e:
                messagebox.showerror("失败", str(e))

        def del_batches(keys, label):
            keys = [k for k in keys if k]
            if not keys:
                messagebox.showinfo("提示", "没有可撤销的批次")
                return
            n_rows = sum(1 for r in added_records() if r[5] in keys)
            if not messagebox.askyesno("确认撤销批次",
                                       "撤销「%s」批次的 %d 张卡？\n"
                                       "（会先备份存档；阵容/比赛数据里对这张卡的引用一并清掉）"
                                       % (label, n_rows)):
                return
            try:
                stats, bk = remove_added_batches(keys)
                messagebox.showinfo("完成", stats_msg(stats, bk))
                reload2()
                refresh()
            except Exception as e:
                messagebox.showerror("失败", str(e))

        def del_selected_batches():
            sel2 = tv2.selection()
            if not sel2:
                messagebox.showinfo("提示", "先选中记录")
                return
            keys = sorted({batch_of.get(i, "") for i in sel2})
            del_batches(keys, "、".join(batch_label(k) for k in keys if k))

        def del_latest_batch():
            recs = added_records()
            if not recs:
                messagebox.showinfo("提示", "没有加卡记录")
                return
            latest = recs[0][5]
            del_batches([latest], batch_label(latest))

        note = ttk.Label(win, text="", style="Warn.TLabel", justify="left", wraplength=780)
        note.grid(row=1, column=0, sticky="w", padx=12, pady=(0, 6))
        note.grid_remove()
        bar = ttk.Frame(win, padding=(12, 0, 12, 12))
        bar.grid(row=2, column=0, sticky="ew")
        ttk.Button(bar, text="刷新", command=reload2).pack(side="left")
        ttk.Button(bar, text="删除选中", command=del_sel).pack(side="left", padx=6)
        ttk.Button(bar, text="撤销选中批次", command=del_selected_batches).pack(side="left", padx=(0, 6))
        ttk.Button(bar, text="撤销最近批次", command=del_latest_batch).pack(side="left")
        repair_btn = ttk.Button(bar, text="补全旧卡字段", command=repair_old)
        ttk.Button(bar, text="关闭", command=win.destroy).pack(side="right")
        reload2()

    def do_max_level(all_players):
        label = "存档内全部球员" if all_players else "加卡器新增的球员"
        if not messagebox.askyesno(
                "确认一键满级",
                "把%s写到满级并自动分配训练点？\n（会先备份存档；无预览满级数据或已满级的卡会跳过）" % label):
            return
        try:
            res = max_level_players(all_players=all_players)
            msg = "已写入 %d 张满级" % len(res.get("changed") or [])
            bk = res.get("backup")
            if bk:
                msg += "\n备份：%s" % bk.name
            sk = res.get("skipped") or []
            if sk:
                counts = {}
                for _cid, why in sk:
                    counts[why] = counts.get(why, 0) + 1
                msg += "\n跳过 %d 张：%s" % (
                    len(sk), "、".join("%s×%d" % (k, v) for k, v in
                                      sorted(counts.items(), key=lambda x: -x[1])[:5]))
            messagebox.showinfo("完成", msg + "\n重启游戏后生效。")
            refresh()
        except Exception as e:
            messagebox.showerror("失败", str(e))

    def show_payload():
        """查看选中卡最终将写入的 payload（只读，便于排查字段问题）。"""
        sel = tv.selection()
        if not sel:
            messagebox.showinfo("提示", "先选一张卡")
            return
        vals = dict(zip(tv["columns"], tv.item(sel[0], "values")))
        cid = vals.get("card_id", "")
        try:
            with connect(readonly=True) as con:
                pay = build_payload(int(cid), con)
        except Exception as e:
            messagebox.showerror("失败", str(e))
            return
        body = json.dumps(pay, ensure_ascii=False, indent=1)
        win = make_dialog("将写入的 payload · %s" % cid, 820, 640)
        win.columnconfigure(0, weight=1)
        win.rowconfigure(0, weight=1)
        box, txt = scrolled(win, tk.Text, wrap="none", font=("Consolas", 10), height=10,
                            bg=C["panel"], fg=C["text"], insertbackground=C["text"],
                            selectbackground=C["select"], relief="flat", padx=10, pady=8,
                            highlightthickness=0)
        box.grid(row=0, column=0, sticky="nsew", padx=12, pady=(12, 0))
        txt.insert("1.0", body)
        txt.configure(state="disabled")
        bar2 = ttk.Frame(win, padding=12)
        bar2.grid(row=1, column=0, sticky="ew")

        def copy_json():
            win.clipboard_clear()
            win.clipboard_append(body)
            status.configure(text="payload JSON 已复制到剪贴板")

        ttk.Button(bar2, text="复制 JSON", command=copy_json).pack(side="left")
        ttk.Label(bar2, text="%d 个字段" % len(pay), style="Muted.TLabel").pack(side="left", padx=8)
        ttk.Button(bar2, text="关闭", command=win.destroy).pack(side="right")

    # ---- 事件绑定 ----
    def selected_ids():
        return [str(tv.item(i, "values")[0]) for i in tv.selection()]

    def update_actions():
        n = len(tv.selection())
        sel_lbl.configure(text="已选 %d 张" % n if n else "未选择")
        add_btn.configure(text="加入选中（%d）" % n if n > 1 else "加入选中")
        for b in (add_btn, club_btn, payload_btn):
            b.state(["!disabled"] if n else ["disabled"])

    def copy_ids():
        ids = selected_ids()
        if ids:
            root.clipboard_clear()
            root.clipboard_append("\n".join(ids))
            status.configure(text="已复制 %d 个卡号" % len(ids))

    def reset_filters():
        ui_lock["busy"] = True
        try:
            for var, value in ((q, ""), (typ, "全部"), (star_var, "全部"), (pos_var, "全部"),
                               (club_var, ""), (nation_var, ""), (only_new, True), (only_ref, False)):
                var.set(value)
        finally:
            ui_lock["busy"] = False
        apply_filter()

    def menu(parent):
        return tk.Menu(parent, tearoff=False, bg=C["field"], fg=C["text"], bd=0,
                       activebackground=C["select"], activeforeground="#ffffff")

    more = menu(more_btn)
    more.add_command(label="打开备份目录",
                     command=lambda: os.startfile(BACKUPS) if BACKUPS.exists() else None)
    more.add_command(label="打开日志", command=lambda: os.startfile(LOG) if LOG.exists() else None)
    more.add_separator()
    more.add_command(label="一键满级：加卡器新增…", command=lambda: do_max_level(False))
    more.add_command(label="一键满级：存档全部…", command=lambda: do_max_level(True))
    more.add_separator()
    more.add_command(label="撤销全部改队…", command=lambda: do_revert_edits(),
                     foreground=C["danger"])
    more_btn["menu"] = more

    ctx = menu(tv)
    ctx.add_command(label="加入选中", command=do_add)
    ctx.add_command(label="加入并改俱乐部…", command=do_add_club)
    ctx.add_command(label="查看 payload", command=show_payload)
    ctx.add_separator()
    ctx.add_command(label="复制卡号", command=copy_ids)

    add_btn.configure(command=do_add)
    addmax_btn.configure(command=do_add_max_level)
    club_btn.configure(command=do_add_club)
    payload_btn.configure(command=show_payload)
    manage_btn.configure(command=do_manage)
    reset_btn.configure(command=reset_filters)
    reload_btn.configure(command=refresh)

    def poll_game():
        try:
            r = game_running()
            game_lbl.configure(text=("● 游戏运行中：" + "、".join(r)) if r else "")
        except Exception:
            pass
        root.after(3000, poll_game)

    # ---- 拖动连续选择 / Ctrl+A 全选 / 预览防抖 ----
    drag = {"anchor": None, "last": None}
    preview_job = {"id": None}

    def schedule_preview(*_):
        update_actions()
        if preview_job["id"]:
            root.after_cancel(preview_job["id"])
        preview_job["id"] = root.after(120, update_preview)

    def _press(event):
        drag["anchor"] = tv.identify_row(event.y) or None
        drag["last"] = drag["anchor"]

    def _drag(event):
        if not drag["anchor"]:
            return
        item = tv.identify_row(event.y)
        if not item:
            # 拖出可视区时滚动，便于长距离选择
            if event.y < 24:
                tv.yview_scroll(-1, "units")
            elif event.y > tv.winfo_height() - 24:
                tv.yview_scroll(1, "units")
            return
        if item == drag["last"]:
            return
        drag["last"] = item
        a, b = tv.index(drag["anchor"]), tv.index(item)
        tv.selection_set(tv.get_children()[min(a, b):max(a, b) + 1])

    def select_all(event=None):
        items = tv.get_children()
        if items:
            tv.selection_set(items)
            tv.focus(items[-1])
            status.configure(text="已全选当前列表 %d 张（只选了筛出来的行）" % len(items))
        return "break"

    def on_double(event):
        if tv.identify_region(event.x, event.y) == "cell":
            do_add()
            return "break"

    def on_enter(event):
        if tv.selection():
            do_add()
        return "break"

    def on_context(event):
        item = tv.identify_row(event.y)
        if not item:
            return
        if item not in tv.selection():
            tv.selection_set(item)
        ctx.tk_popup(event.x_root, event.y_root)

    def focus_search(event=None):
        search.focus_set()
        search.select_range(0, "end")
        return "break"

    tv.bind("<<TreeviewSelect>>", schedule_preview)
    tv.bind("<ButtonPress-1>", _press)
    tv.bind("<B1-Motion>", _drag)
    tv.bind("<ButtonRelease-1>", lambda e: schedule_save())
    tv.bind("<Double-1>", on_double)
    tv.bind("<Return>", on_enter)
    tv.bind("<Button-3>", on_context)
    tv.bind("<Control-a>", select_all)
    tv.bind("<Control-c>", lambda e: copy_ids())
    root.bind("<Control-f>", focus_search)
    root.bind("<F5>", refresh)
    search.bind("<Escape>", lambda e: q.set(""))
    for var in (q, club_var, nation_var):       # 打字类输入防抖
        var.trace_add("write", filter_soon)
    for var in (typ, star_var, pos_var, only_new, only_ref):
        var.trace_add("write", apply_filter)
    lang_zh.trace_add("write", relabel)
    src_var.trace_add("write", on_source_change)
    clear_preview()
    update_actions()
    refresh()
    poll_game()
    root.mainloop()


if __name__ == "__main__":
    gui()
