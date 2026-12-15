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
- 布局是 grid：表格列 weight=1、按钮列与预览列固定宽度；**不要改回 pack**（老坑：按钮被挤进缝隙）。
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


def gui():
    _sync()
    import tkinter as tk
    from tkinter import messagebox, ttk


    cfg = load_settings()
    flt = cfg.get("filters") if isinstance(cfg.get("filters"), dict) else {}
    root = tk.Tk()
    root.title("ef27 养成版 · 加卡器 v0.7.2（原版/自制 · PID 卡种 / 筛选 / 排序 / 批次撤销）")
    root.geometry(fit_geometry(cfg.get("geometry") or "1460x860",
                               root.winfo_screenwidth(), root.winfo_screenheight()))
    # 用 grid 布局：第 0 列（表格）吃掉多余宽度，按钮列/预览列固定宽度，
    # 窗口再小也不会把右侧按钮压成一两个字（旧版 pack 顺序错误导致按钮挤在表格与预览之间的缝里）
    root.minsize(1080, 640)
    root.columnconfigure(0, weight=1)
    root.rowconfigure(2, weight=1)

    bar = ttk.Frame(root, padding=(8, 8, 8, 2))
    bar.grid(row=0, column=0, sticky="ew")
    # 多余宽度给行尾的空列（第 10 列），**不要**给搜索框所在的第 1 列：
    # 否则窗口一宽，搜索框会把右边的「数据源/卡种/星级/位置」整排挤出右边缘（实测 1879 宽时卡种不可见）。
    bar.columnconfigure(1, weight=0)
    bar.columnconfigure(10, weight=1)
    ttk.Label(bar, text="搜索（空格分隔：卡号/球员/设计码/设计名）").grid(row=0, column=0, sticky="w")
    q = tk.StringVar(value=str(flt.get("search") or ""))
    ttk.Entry(bar, textvariable=q, width=24).grid(row=0, column=1, sticky="ew", padx=(6, 12))
    ttk.Label(bar, text="数据源").grid(row=0, column=2, sticky="w")
    src_saved = str(flt.get("source") or "原版")
    src_var = tk.StringVar(value=src_saved if src_saved in ("原版", "自制") else "原版")
    src_combo = ttk.Combobox(bar, textvariable=src_var, values=["原版", "自制"],
                             width=6, state="readonly")
    src_combo.grid(row=0, column=3, padx=(4, 12))
    ttk.Label(bar, text="卡种").grid(row=0, column=4, sticky="w")
    typ = tk.StringVar(value=type_label(str(flt.get("type") or "全部")))
    typ_combo = ttk.Combobox(bar, textvariable=typ, values=["全部"], width=11, state="readonly")
    typ_combo.grid(row=0, column=5, padx=(4, 12))
    ttk.Label(bar, text="星级").grid(row=0, column=6, sticky="w")
    star_var = tk.StringVar(value=str(flt.get("stars") or "全部"))
    star_combo = ttk.Combobox(bar, textvariable=star_var,
                              values=["全部", "1★", "2★", "3★", "4★", "5★"],
                              width=6, state="readonly")
    star_combo.grid(row=0, column=7, padx=(4, 12))
    ttk.Label(bar, text="位置").grid(row=0, column=8, sticky="w")
    pos_var = tk.StringVar(value=str(flt.get("position") or "全部"))
    pos_combo = ttk.Combobox(bar, textvariable=pos_var, values=["全部"], width=6, state="readonly")
    pos_combo.grid(row=0, column=9, padx=(4, 0))

    bar2 = ttk.Frame(root, padding=(8, 0, 8, 4))
    bar2.grid(row=1, column=0, sticky="ew")
    bar2.columnconfigure(8, weight=1)
    ttk.Label(bar2, text="俱乐部").grid(row=0, column=0, sticky="w")
    club_var = tk.StringVar(value=str(flt.get("club") or ""))
    club_combo = ttk.Combobox(bar2, textvariable=club_var, values=[""], width=20)
    club_combo.grid(row=0, column=1, padx=(4, 8))
    ttk.Label(bar2, text="国家队").grid(row=0, column=2, sticky="w")
    nation_var = tk.StringVar(value=str(flt.get("nation") or ""))
    nation_combo = ttk.Combobox(bar2, textvariable=nation_var, values=[""], width=13)
    nation_combo.grid(row=0, column=3, padx=(4, 8))
    ttk.Label(bar2, text="（中英/别名，可下拉）", foreground="#8fa0bb").grid(row=0, column=4, sticky="w")
    only_new = tk.BooleanVar(value=bool(flt.get("only_new", True)))
    ttk.Checkbutton(bar2, text="只看未拥有", variable=only_new).grid(row=0, column=5, padx=(10, 8))
    only_ref = tk.BooleanVar(value=bool(flt.get("only_ref", False)))
    ref_chk = ttk.Checkbutton(bar2, text="只看有官方数据", variable=only_ref)
    ref_chk.grid(row=0, column=6, padx=(0, 8))
    lang_zh = tk.BooleanVar(value=bool(cfg.get("lang_zh", False)))
    ttk.Checkbutton(bar2, text="中文名", variable=lang_zh).grid(row=0, column=7, padx=(0, 8))
    ttk.Label(bar2, text="Ctrl+A 全选 · 拖动连续选择", foreground="#8fa0bb").grid(
        row=0, column=9, sticky="e")

    # 主体：表格（可伸缩） | 按钮列（固定） | 预览列（固定）
    body = ttk.Frame(root)
    body.grid(row=2, column=0, sticky="nsew")
    body.columnconfigure(0, weight=1)
    body.rowconfigure(0, weight=1)

    table = ttk.Frame(body)
    table.grid(row=0, column=0, sticky="nsew", padx=(8, 0))
    cols = ("card_id", "name", "position", "type", "club", "nation", "design_code", "title", "date",
            "ovr", "stars", "owned", "ref", "edit", "limit")
    tv = ttk.Treeview(table, columns=cols, show="headings", height=22, selectmode="extended")
    heads = {"card_id": "卡号", "name": "球员", "position": "位置", "type": "卡种",
             "club": "俱乐部", "nation": "国家队", "design_code": "设计码", "title": "设计",
             "date": "上线", "ovr": "OVR", "stars": "星级", "owned": "拥有", "ref": "数据",
             "edit": "改", "limit": "上限"}
    widths = {"card_id": 140, "name": 120, "position": 46, "type": 72, "club": 110,
              "nation": 92, "design_code": 80, "title": 150, "date": 80, "ovr": 44,
              "stars": 48, "owned": 42, "ref": 42, "edit": 46, "limit": 42}
    for c in cols:
        tv.heading(c, text=heads[c], command=lambda c=c: sort_by(c))
        tv.column(c, width=int((cfg.get("columns") or {}).get(c) or widths[c]), anchor="w")
    vsb = ttk.Scrollbar(table, orient="vertical", command=tv.yview)
    hsb = ttk.Scrollbar(table, orient="horizontal", command=tv.xview)
    tv.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
    tv.grid(row=0, column=0, sticky="nsew")
    vsb.grid(row=0, column=1, sticky="ns")
    hsb.grid(row=1, column=0, sticky="ew")
    table.rowconfigure(0, weight=1)
    table.columnconfigure(0, weight=1)

    btns = ttk.Frame(body, padding=(10, 2, 6, 0))
    btns.grid(row=0, column=1, sticky="n")

    side = ttk.Frame(body, padding=(8, 2, 8, 0))
    side.grid(row=0, column=2, sticky="n")
    title_lbl = ttk.Label(side, text="选择一张卡查看预览", font=("", 10),
                          wraplength=250, justify="left")
    title_lbl.pack(anchor="w")
    prev_lbl = ttk.Label(side, text="")
    prev_lbl.pack(pady=(6, 4))
    wait_lbl = ttk.Label(side, text="", foreground="#e0a030", wraplength=250, justify="left")
    wait_lbl.pack(anchor="w", pady=(2, 0))
    info_lbl = ttk.Label(side, text="", justify="left", foreground="#8fa0bb", wraplength=250)
    info_lbl.pack(anchor="w")

    # 底部两行：状态单独一行（永远占满宽度，不会被按钮挤掉），下面一行只放右下角的管理按钮
    status = ttk.Label(root, text="", foreground="#8fa0bb", anchor="e")
    status.grid(row=3, column=0, sticky="ew", padx=8)
    bottom = ttk.Frame(root, padding=(8, 0, 8, 4))
    bottom.grid(row=4, column=0, sticky="ew")

    rows = []
    ui_lock = {"busy": False}      # 重建下拉值时不触发 apply_filter，避免一次操作跑好几遍
    pool_stat = {"team": 0, "store": 0, "custom_owned": 0, "custom_total": 0}
    edit_map = {}                  # 卡号 -> 改队记录（外部 club-edits.json）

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
    sort_state = {"col": str(sort_cfg.get("col") or "ovr"), "desc": bool(sort_cfg.get("desc", True))}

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
            "geometry": root.geometry(),
            "lang_zh": bool(lang_zh.get()),
            "filters": {"search": q.get(), "type": typ.get(), "stars": star_var.get(),
                        "position": pos_var.get(), "source": src_var.get(),
                        "club": club_var.get(), "nation": nation_var.get(),
                        "only_new": bool(only_new.get()), "only_ref": bool(only_ref.get())},
            "columns": {c: int(tv.column(c, "width")) for c in cols},
            "sort": dict(sort_state),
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

    def apply_filter(*_):
        if ui_lock["busy"]:
            return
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
                str(r["stars"]) if r["stars"] else "—", own_tag,
                data_tag,
                "俱乐部" if r["card_id"] in edit_map else "",
                r.get("level_limit") or "")

    def _insert_rows(batch):
        for r in batch:
            tv.insert("", "end", values=_row_values(r))

    def render_chunk(*_):
        """兼容旧引用：立即补齐剩余行。"""
        _insert_rows(matched[len(tv.get_children()):])

    def update_preview(*_):
        sel = tv.selection()
        if not sel:
            prev_lbl.configure(image="")
            prev_lbl.image = None
            info_lbl.configure(text="")
            wait_lbl.configure(text="")
            title_lbl.configure(text="选择一张卡查看预览")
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
               "stars": int(vals["stars"]) if str(vals.get("stars") or "").isdigit() else 0,
               "level_limit": vals.get("limit", "")}
        info_lbl.configure(text="卡号：%s\n卡种：%s\n俱乐部：%s\n国家队：%s\n设计码：%s\n设计：%s\n上线：%s\nOVR：%s\n星级：%s\n等级上限：%s"
                           % (cid, row["type"], row["club"] or "-", row["nation"] or "-",
                              row["design_code"], row["title"] or "-", row["date"] or "-",
                              row["ovr"] or "-", ("★" * row["stars"]) if row["stars"] else "-",
                              row["level_limit"] or "-"))
        title_lbl.configure(text=(name or "（未知球员）")[:22])
        # 官方卡：cue4parse 导原画；自制卡：立绘在工坊容器里，读它（见 workshop_art.py）
        resource = art_resource(cid, has_ref)
        if resource:
            cached = art_cache_path(resource)
            if cached.is_file():
                if _png_is_black(cached):
                    try:
                        cached.unlink()   # 旧版选择器留下的黑底缓存，删掉重导
                    except OSError:
                        pass
                else:
                    show_art(cached, name, row, "工坊卡面" if is_custom else "官方原画")
                    return
        # 没有缓存：先显示模拟卡面 + 等待提示，后台取真实卡面
        show_simulated(row)
        if is_custom:
            if not getattr(update_preview, "_busy", False):
                update_preview._busy = True
                wait_lbl.configure(text="⏳ 正在从工坊容器读卡面…")

                def work_custom():
                    err = None
                    path = None
                    try:
                        try:
                            path = export_workshop_art(cid)      # 直读容器快照（开发机才有，快）
                        except Exception:
                            path = export_custom_art(cid)        # 和官方卡同一条 cue4parse 链
                    except Exception as e:
                        err = e
                    update_preview._busy = False

                    def done():
                        if path:
                            show_art(path, name, row, "工坊卡面")
                            status.configure(text="工坊卡面已读取：%s" % path.name)
                        else:
                            wait_lbl.configure(text="")
                            status.configure(text="自制卡没有工坊立绘：%s" % str(err)[:70])
                    root.after(0, done)

                import threading
                threading.Thread(target=work_custom, daemon=True).start()
            return
        if resource and not getattr(update_preview, "_busy", False):
            update_preview._busy = True
            wait_lbl.configure(text="⏳ 正在导出官方原画（约 2 秒），请稍候…")
            status.configure(text="正在导出官方原画…")

            def work():
                try:
                    path = export_official_art(resource)
                    err = None
                except Exception as e:
                    path, err = None, e
                update_preview._busy = False

                def done():
                    if path:
                        show_art(path, name, row)
                        status.configure(text="原画已导出：%s" % path.name)
                    else:
                        wait_lbl.configure(text="")
                        status.configure(text="原画导出失败：%s" % str(err)[:80])
                root.after(0, done)

            import threading
            threading.Thread(target=work, daemon=True).start()

    def show_art(path, name, row, suffix="官方原画"):
        try:
            img = render_rendered_card(path, row)
            photo = tk.PhotoImage(data=_png_bytes(img))
            prev_lbl.configure(image=photo)
            prev_lbl.image = photo
            title_lbl.configure(text=(name or "（未知球员）")[:22] + " · " + suffix)
            wait_lbl.configure(text="")
        except Exception as e:
            wait_lbl.configure(text="")
            info_lbl.configure(text="卡面渲染失败：%s" % e)

    def show_simulated(row):
        try:
            cardface = _load_cardface()
            img = _render_preview(cardface, row)
            photo = tk.PhotoImage(data=_png_bytes(img))
            prev_lbl.configure(image=photo)
            prev_lbl.image = photo
        except Exception as e:
            prev_lbl.configure(image="")
            prev_lbl.image = None
            info_lbl.configure(text="预览失败：%s" % e)

    def _png_bytes(img):
        import io
        buf = io.BytesIO()
        img.convert("RGB").save(buf, format="PNG")
        return buf.getvalue()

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
        win = tk.Toplevel(root)
        win.title("加入并改俱乐部（%d 张）" % len(ids))
        win.geometry("760x460")
        barz = ttk.Frame(win, padding=8)
        barz.pack(fill="x")
        ttk.Label(barz, text="新俱乐部").pack(side="left")
        pick = tk.StringVar()
        combo = ttk.Combobox(barz, textvariable=pick, values=labels, width=30)
        combo.pack(side="left", padx=6)
        ttk.Label(barz, text="英文队名，可模糊输入；联赛按该队多数联赛自动带",
                  foreground="#8fa0bb").pack(side="left")
        note = ttk.Label(win, text="（先选一个俱乐部）", foreground="#c08030", padding=(8, 2))
        note.pack(anchor="w")
        box = ttk.Frame(win, padding=(8, 0))
        box.pack(fill="both", expand=True)
        tv3 = ttk.Treeview(box, columns=("card_id", "name", "club", "league"), show="headings",
                           height=10)
        for c, h, w in (("card_id", "卡号", 140), ("name", "球员", 190),
                        ("club", "现俱乐部", 170), ("league", "现联赛", 90)):
            tv3.heading(c, text=h)
            tv3.column(c, width=w, anchor="w")
        tv3.pack(fill="both", expand=True)
        for it in items:
            tv3.insert("", "end", values=(it["card_id"], it["name"], it["club"],
                                          it.get("limit") and "" or ""))
        bar3 = ttk.Frame(win, padding=8)
        bar3.pack(fill="x")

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
                    reg[k]["label_zh"], k, lg if lg else "查不到，保持原值"))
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
        ttk.Button(bar3, text="确认加入并改俱乐部", command=go).pack(side="right", padx=8)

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
            stored = warehouse_ids()
            stored_in_sel = [i for i in ids if i in stored]
            if skipped:
                msg += "\n跳过（已拥有）%d 张" % len(skipped)
                if stored_in_sel:
                    msg += "，其中 %d 张在仓库（游戏内解约过，仓库里的卡也算已拥有）" % len(stored_in_sel)
            if missing:
                msg += "\n跳过（模板池不存在）%d 张" % len(missing)
            if failed:
                msg += "\n失败 %d 张" % len(failed)
            msg += "\n备份：%s\n\n重启游戏后生效：等级 1 / 上限见列表「上限」列。" % bk.name
            messagebox.showinfo("完成", msg)
            refresh()
        except Exception as e:
            messagebox.showerror("失败", str(e))

    def do_manage():
        win = tk.Toplevel(root)
        win.title("已加卡记录（可多选删除）")
        win.geometry("780x480")
        cols2 = ("card_id", "serial", "name", "ovr", "batch", "state")
        tv2 = ttk.Treeview(win, columns=cols2, show="headings", selectmode="extended")
        for c, h, w in (("card_id", "卡号", 150), ("serial", "serial", 70), ("name", "球员", 200),
                        ("ovr", "OVR", 50), ("batch", "批次", 90), ("state", "状态", 80)):
            tv2.heading(c, text=h)
            tv2.column(c, width=w, anchor="w")
        tv2.pack(fill="both", expand=True, padx=8, pady=8)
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
                note.pack(fill="x", padx=10, pady=(0, 4), before=bar)
                repair_btn.configure(text="补全旧卡字段（%d）" % broken_n)
                repair_btn.pack(side="left", padx=(0, 6))
            else:
                note.pack_forget()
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

        bar = ttk.Frame(win, padding=(8, 0))
        bar.pack(fill="x")
        note = ttk.Label(win, text="", foreground="#c08030", justify="left")
        ttk.Button(bar, text="刷新", command=reload2).pack(side="left")
        ttk.Button(bar, text="删除选中", command=del_sel).pack(side="left", padx=6)
        ttk.Button(bar, text="撤销选中批次", command=del_selected_batches).pack(side="left", padx=(0, 6))
        ttk.Button(bar, text="撤销最近批次", command=del_latest_batch).pack(side="left")
        repair_btn = ttk.Button(bar, text="补全旧卡字段", command=repair_old)
        ttk.Button(bar, text="关闭", command=win.destroy).pack(side="right")
        reload2()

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
        win = tk.Toplevel(root)
        win.title("将写入的 payload · %s" % cid)
        win.geometry("820x640")
        box = ttk.Frame(win)
        box.pack(fill="both", expand=True, padx=8, pady=(8, 0))
        txt = tk.Text(box, wrap="none", font=("Consolas", 9))
        sb2 = ttk.Scrollbar(box, orient="vertical", command=txt.yview)
        txt.configure(yscrollcommand=sb2.set)
        txt.pack(side="left", fill="both", expand=True)
        sb2.pack(side="right", fill="y")
        txt.insert("1.0", body)
        txt.configure(state="disabled")
        bar2 = ttk.Frame(win)
        bar2.pack(fill="x", padx=8, pady=8)

        def copy_json():
            win.clipboard_clear()
            win.clipboard_append(body)
            status.configure(text="payload JSON 已复制到剪贴板")

        ttk.Button(bar2, text="复制 JSON", command=copy_json).pack(side="left")
        ttk.Label(bar2, text="%d 个字段" % len(pay), foreground="#8fa0bb").pack(side="left", padx=8)
        ttk.Button(bar2, text="关闭", command=win.destroy).pack(side="right")

    # 按钮列固定宽度：grid 的 column 1 不参与伸缩，窗口再窄也不会被压成一两个字
    BTN_W = 18
    for text, cmd in (("加入选中（可多选）", do_add),
                      ("加入并改俱乐部…", do_add_club),
                      ("查看 payload", show_payload),
                      ("刷新列表", refresh),
                      ("退出", on_close)):
        ttk.Button(btns, text=text, width=BTN_W, command=cmd).pack(fill="x", pady=2)
    game_lbl = ttk.Label(btns, text="", foreground="#c0504d", wraplength=150, justify="left")
    game_lbl.pack(fill="x", pady=(8, 0))
    # 管理类按钮放右下角（pack side=right 是从右往左排）
    for text, cmd in (("打开日志", lambda: os.startfile(LOG) if LOG.exists() else None),
                      ("打开备份目录", lambda: os.startfile(BACKUPS) if BACKUPS.exists() else None),
                      ("撤销全部改队", lambda: do_revert_edits()),
                      ("管理加卡记录", do_manage)):
        ttk.Button(bottom, text=text, command=cmd).pack(side="right", padx=(6, 0))

    def poll_game():
        try:
            r = game_running()
            game_lbl.configure(text=("游戏运行中：" + "、".join(r)) if r else "")
        except Exception:
            pass
        root.after(3000, poll_game)

    # ---- 拖动连续选择 / Ctrl+A 全选 / 预览防抖 ----
    drag = {"anchor": None, "last": None}
    preview_job = {"id": None}

    def schedule_preview(*_):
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

    tv.bind("<<TreeviewSelect>>", schedule_preview)
    tv.bind("<ButtonPress-1>", _press)
    tv.bind("<B1-Motion>", _drag)
    tv.bind("<ButtonRelease-1>", lambda e: schedule_save())
    tv.bind("<Control-a>", select_all)
    q.trace_add("write", apply_filter)
    typ.trace_add("write", apply_filter)
    club_var.trace_add("write", apply_filter)
    nation_var.trace_add("write", apply_filter)
    lang_zh.trace_add("write", relabel)
    star_var.trace_add("write", apply_filter)
    pos_var.trace_add("write", apply_filter)
    only_new.trace_add("write", apply_filter)
    only_ref.trace_add("write", apply_filter)
    src_var.trace_add("write", on_source_change)
    refresh()
    poll_game()
    root.mainloop()




if __name__ == "__main__":
    gui()
