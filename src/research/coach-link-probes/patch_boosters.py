# -*- coding: utf-8 -*-
r"""Add coach booster (增能) replacement: catalog, writer, UI, toolbar button."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
EDITOR = ROOT / 'Trians' / 'efb27-player-editor' / 'editor.py'
if not EDITOR.is_file():
    raise SystemExit('缺少 %s（V3 没有 Trians 目录，不回退旧环境）' % EDITOR)
text = EDITOR.read_text(encoding='utf-8')

HELPERS = r'''@lru_cache(maxsize=1)
def coach_booster_catalog():

    """只读解析 cpk 的 CoachBooster.bin，返回 {增能编号: 属性/加成}。"""

    runtime = GAME / "runtime"
    if str(runtime) not in sys.path:
        sys.path.insert(0, str(runtime))
    try:
        import native_cpk
    except Exception as exc:  # noqa: BLE001
        raise ValueError("读取增能表需要 runtime/native_cpk.pyd：%s" % exc)

    labels = {}
    attr_path = GAME / "studio/resources/native-coach-attributes.json"
    if attr_path.is_file():
        with attr_path.open(encoding="utf-8") as stream:
            for row in json.load(stream)["rows"]:
                labels[int(row["native_enum"])] = row.get("label") or str(row["native_enum"])

    table = {}
    for name in ("dt870_console_win.cpk", "dt200_console_all.cpk"):
        cpk_path = GAME / "game/cpk" / name
        if not cpk_path.is_file():
            continue
        with cpk_path.open("rb") as stream:
            cpk = native_cpk.Cpk(stream.read())
        try:
            raw = native_cpk.unwrap(cpk.read("common/etc/pesdb/CoachBooster.bin"))
        except Exception:  # noqa: BLE001
            continue
        for index in range(0, len(raw) - 3, 4):
            value = int.from_bytes(raw[index:index + 4], "little")
            booster_id = value & 0x3FF
            amount = (value >> 10) & 31
            attribute = (value >> 15) & 31
            if amount:
                caption = "%s +%s" % (labels.get(attribute, "属性 %s" % attribute), amount)
            else:
                caption = "无加成"
            table[booster_id] = {
                "id": booster_id,
                "amount": amount,
                "attribute": attribute,
                "label": labels.get(attribute, "属性 %s" % attribute),
                "caption": caption,
            }
        if table:
            break
    if not table:
        raise ValueError("没有找到可用的 CoachBooster.bin。")
    table.setdefault(0, {"id": 0, "amount": 0, "attribute": -1, "label": "无", "caption": "无增能"})
    return table


def coach_booster_text(booster_id):

    info = coach_booster_catalog().get(booster_id)
    if info is None:
        return "增能 %s：表里没有定义" % booster_id
    if booster_id == 0:
        return "增能：无\n编号：0（不提供加成）"
    return "增能：%s\n属性：%s\n加成：+%s\n编号：%s" % (
        info["caption"], info["label"], info["amount"], booster_id)


def coach_booster_choices():

    catalog = coach_booster_catalog()
    used, choices = set(), []
    for booster_id in sorted(catalog):
        name = catalog[booster_id]["caption"]
        if name in used:
            name = "%s · %s" % (name, booster_id)
        used.add(name)
        choices.append((name, booster_id))
    return choices


def write_coach_boosters(path, key, expected, changes):

    if is_official_save(path):
        require_game_closed()
    elif not writable(path):
        raise ValueError("此存档为只读。")

    if not changes or any(slot not in (0, 1) or type(value) is not int or not 0 <= value <= 1023
                          for slot, value in changes.items()):
        raise ValueError("只能替换增能 1/2，编号须在 0～1023。")

    catalog = coach_booster_catalog()
    for value in changes.values():
        if value not in catalog:
            raise ValueError("增能 %s 不在当前增能表里。" % value)

    with closing(database(path, "rw")) as conn, conn:

        conn.execute("BEGIN IMMEDIATE")

        payload = read_coach_links(conn, key)

        if list(payload["ability_id"]) != list(expected):
            raise ValueError("该教练的增能已变化，请刷新后再试。")

        backup = snapshot(path, LAB / "backups" / ("coach-boosters-%s.sqlite3" % uuid4().hex))

        ids = list(payload["ability_id"])
        for slot, value in changes.items():
            ids[slot] = value
        payload["ability_id"] = ids

        conn.execute("UPDATE coaches SET json=? WHERE coach_id=? AND serial=?",
                     (json.dumps(payload, ensure_ascii=False, separators=(",", ":")), *key))

        if read_coach_links(conn, key)["ability_id"] != ids:
            raise ValueError("教练增能写入校验失败。")

    with closing(database(path)) as conn:
        saved = read_coach_links(conn, key)
        if list(saved["ability_id"]) != ids:
            raise ValueError("提交后的增能值已变化。备份：%s" % backup)

    record_after_save(path, backup, ("coach",))

    return saved, backup


'''

UI = r'''    def open_coach_boosters(self):

        path = self.path
        choices = coach_booster_choices()
        by_name = dict(choices)
        by_id = {booster_id: name for name, booster_id in choices}

        with closing(database(path)) as conn:
            rows = conn.execute("SELECT coach_id, serial, json FROM coaches ORDER BY serial").fetchall()
        if not rows:
            raise ValueError("当前存档里没有已拥有的教练。")

        page = tk.Toplevel(self.root)
        page.title("增能替换")
        page.transient(self.root)
        page.geometry("1140x720")

        panel = ttk.Frame(page, padding=14)
        panel.pack(fill="both", expand=True)

        ttk.Label(panel, text="左侧选教练，右侧替换两个增能槽。只改存档 ability_id 的前两位，不动 cpk。",
                  style="Muted.TLabel").pack(anchor="w")

        body = ttk.Frame(panel)
        body.pack(fill="both", expand=True, pady=(10, 0))
        body.columnconfigure(0, weight=3)
        body.columnconfigure(1, weight=2)
        body.rowconfigure(0, weight=1)

        left = ttk.Frame(body)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 14))
        left.rowconfigure(0, weight=1)
        left.columnconfigure(0, weight=1)

        tree = ttk.Treeview(left, columns=("coach", "serial", "booster1", "booster2"),
                            show="headings", height=20)
        for column, title, width in (("coach", "教练", 200), ("serial", "实例", 110),
                                     ("booster1", "增能 1", 300), ("booster2", "增能 2", 300)):
            tree.heading(column, text=title)
            tree.column(column, width=width, anchor="w")
        yscroll = ttk.Scrollbar(left, orient="vertical", command=tree.yview)
        xscroll = ttk.Scrollbar(left, orient="horizontal", command=tree.xview)
        tree.configure(yscrollcommand=yscroll.set, xscrollcommand=xscroll.set)
        tree.grid(row=0, column=0, sticky="nsew")
        yscroll.grid(row=0, column=1, sticky="ns")
        xscroll.grid(row=1, column=0, sticky="ew")

        right = ttk.Frame(body)
        right.grid(row=0, column=1, sticky="nsew")
        right.columnconfigure(0, weight=1)
        right.rowconfigure(2, weight=1)
        right.rowconfigure(5, weight=1)

        ttk.Label(right, text="增能 1", style="Section.TLabel").grid(row=0, column=0, sticky="w")
        first = ttk.Combobox(right, values=[name for name, _ in choices], state="readonly",
                             font=("Microsoft YaHei UI", 11))
        first.grid(row=1, column=0, sticky="ew", pady=(4, 6))

        def make_description(row):

            holder = ttk.Frame(right)
            holder.grid(row=row, column=0, sticky="nsew")
            holder.rowconfigure(0, weight=1)
            holder.columnconfigure(0, weight=1)
            widget = tk.Text(holder, height=8, wrap="word", bg=PANEL, fg=TEXT,
                             relief="flat", highlightthickness=1, highlightbackground=EDGE,
                             highlightcolor=EDGE, insertbackground=TEXT,
                             font=("Microsoft YaHei UI", 12), padx=12, pady=10,
                             spacing1=2, spacing3=6, cursor="arrow")
            widget.grid(row=0, column=0, sticky="nsew")
            bar = ttk.Scrollbar(holder, orient="vertical", command=widget.yview)
            bar.grid(row=0, column=1, sticky="ns")
            widget.configure(yscrollcommand=bar.set, state="disabled")
            return widget

        text1 = make_description(2)

        ttk.Label(right, text="增能 2", style="Section.TLabel").grid(row=3, column=0, sticky="w", pady=(14, 0))
        second = ttk.Combobox(right, values=[name for name, _ in choices], state="readonly",
                              font=("Microsoft YaHei UI", 11))
        second.grid(row=4, column=0, sticky="ew", pady=(4, 6))
        text2 = make_description(5)

        footer = ttk.Frame(panel)
        footer.pack(fill="x", pady=(10, 0))

        status = tk.StringVar()
        ttk.Label(footer, textvariable=status, style="Muted.TLabel", wraplength=760).pack(side="left")

        items = {}

        def describe(_=None):

            for widget, combobox in ((text1, first), (text2, second)):
                booster_id = by_name.get(combobox.get())
                body_text = coach_booster_text(booster_id) if booster_id is not None else "未选择增能"
                widget.configure(state="normal")
                widget.delete("1.0", "end")
                widget.insert("1.0", body_text)
                widget.configure(state="disabled")

        def show(_=None):

            selection = tree.selection()
            if not selection:
                return
            entry = items[selection[0]]
            for combobox, slot in ((first, 0), (second, 1)):
                combobox.set(by_id.get(entry["ids"][slot], ""))
            coach_id, serial = entry["key"]
            status.set("教练 %s · 实例 %s" % (coach_id, serial))
            describe()

        def save():

            selection = tree.selection()
            if not selection:
                status.set("先选一名教练。")
                return
            entry = items[selection[0]]
            ids = entry["ids"]
            changes = {}
            for combobox, slot in ((first, 0), (second, 1)):
                booster_id = by_name.get(combobox.get())
                if booster_id is not None and booster_id != ids[slot]:
                    changes[slot] = booster_id
            if not changes:
                status.set("增能没有变化。")
                return
            saved, backup = write_coach_boosters(path, entry["key"], ids, changes)
            entry["ids"] = list(saved["ability_id"])
            tree.item(selection[0], values=(tree.item(selection[0], "values")[0],
                                            entry["key"][1], entry["ids"][0], entry["ids"][1]))
            status.set("已保存并回读。备份 %s" % backup.name)

        for coach_id, serial, raw in rows:
            coach = json.loads(raw)
            ids = coach.get("ability_id")
            if not isinstance(ids, list) or len(ids) != 4:
                continue
            name = coach.get("name") or coach.get("name_en") or "未命名教练"
            item = tree.insert("", "end", values=(name, serial, ids[0], ids[1]))
            items[item] = {"key": (coach_id, serial), "ids": list(ids)}

        ttk.Button(footer, text="保存", command=save).pack(side="right", padx=(8, 0))
        ttk.Button(footer, text="刷新", command=lambda: (page.destroy(), self.run(self.open_coach_boosters))).pack(
            side="right")

        tree.bind("<<TreeviewSelect>>", show)
        first.bind("<<ComboboxSelected>>", describe)
        second.bind("<<ComboboxSelected>>", describe)

        if items:
            first_item = next(iter(items))
            tree.selection_set(first_item)
            tree.focus(first_item)
            show()

'''

# 1) helpers before read_coach_links
anchor1 = 'def read_coach_links(conn, key):'
i = text.index(anchor1)
text = text[:i] + HELPERS + text[i:]

# 2) UI before open_records
anchor3 = '    def open_records(self):'
i = text.index(anchor3)
text = text[:i] + UI + text[i:]

# 4) toolbar button after 替换心有灵犀
old_btn = '''        ttk.Button(toolbar, text="替换心有灵犀", command=lambda: self.run(self.open_coach_links)).pack(

            side="left", padx=(0, 8))'''
new_btn = old_btn + '''

        ttk.Button(toolbar, text="增能替换", command=lambda: self.run(self.open_coach_boosters)).pack(

            side="left", padx=(0, 8))'''
if old_btn not in text:
    raise SystemExit('toolbar anchor not found')
text = text.replace(old_btn, new_btn, 1)

EDITOR.write_text(text, encoding='utf-8')
print('patched, length', len(text))
