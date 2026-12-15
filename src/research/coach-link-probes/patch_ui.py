# -*- coding: utf-8 -*-
r"""Rewrite the coach-link helpers and UI in editor.py (layout v2)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
EDITOR = ROOT / 'Trians' / 'efb27-player-editor' / 'editor.py'
if not EDITOR.is_file():
    raise SystemExit('缺少 %s（V3 没有 Trians 目录，不回退旧环境）' % EDITOR)
text = EDITOR.read_text(encoding='utf-8')

START1 = '# ---------------- 教练联动（CoachLink，只读读取 + 只写存档） ----------------'
END1 = 'def read_coach_links(conn, key):'
START2 = '    def open_coach_links(self):'
END2 = '    def open_records(self):'

HELPERS = r'''# ---------------- 教练联动（CoachLink，只读读取 + 只写存档） ----------------

LINK_POSITIONS = {1: "CB", 2: "LB", 3: "RB", 4: "DMF", 5: "CMF", 6: "LMF",
                  7: "RMF", 8: "AMF", 9: "LWF", 10: "RWF", 11: "SS", 12: "CF"}

LINK_SOURCE_BITS = {23: [5], 25: [9, 10], 27: [2, 3], 29: [6, 7], 31: [11],
                    34: [1], 36: [4], 38: [12], 39: [2, 3], 41: [6, 7],
                    44: [8], 48: [9, 10]}

LINK_TARGET_BITS = {22: [5], 24: [9, 10], 26: [2, 3], 28: [12], 30: [6, 7],
                    35: [4], 37: [2, 3], 40: [6, 7], 42: [2, 3], 43: [8], 49: [9, 10]}

LINK_EFFECTS = {0: "过顶长传", 1: "斜长传", 2: "积极调整", 3: "突破传球",
                4: "二过一配合", 5: "暗影联动", 6: "双人逼抢"}


@lru_cache(maxsize=1)
def coach_link_catalog():

    """只读解析 cpk 的 CoachLink.bin 和 native-coach-links.json，返回 {id: 描述}。"""

    runtime = GAME / "runtime"
    if str(runtime) not in sys.path:
        sys.path.insert(0, str(runtime))
    try:
        import native_cpk
    except Exception as exc:  # noqa: BLE001
        raise ValueError("读取联动表需要 runtime/native_cpk.pyd：%s" % exc)

    styles = {}
    style_path = GAME / "studio/pc-resources/native-playing-styles.json"
    if style_path.is_file():
        with style_path.open(encoding="utf-8") as stream:
            for row in json.load(stream)["rows"]:
                styles[int(row["id"])] = row.get("label") or row.get("english") or str(row["id"])

    templates = {}
    template_path = GAME / "studio/pc-resources/native-coach-links.json"
    if template_path.is_file():
        with template_path.open(encoding="utf-8") as stream:
            document = json.load(stream)
        for template in document.get("templates") or []:
            templates[int(template["template_id"])] = template

    table = {}
    for name in ("dt870_console_win.cpk", "dt200_console_all.cpk"):
        cpk_path = GAME / "game/cpk" / name
        if not cpk_path.is_file():
            continue
        with cpk_path.open("rb") as stream:
            cpk = native_cpk.Cpk(stream.read())
        try:
            raw = native_cpk.unwrap(cpk.read("common/etc/pesdb/CoachLink.bin"))
        except Exception:  # noqa: BLE001
            continue
        for index in range(0, len(raw) - 7, 8):
            record = raw[index:index + 8]
            link_id = record[0] | ((record[1] & 3) << 8)
            value = int.from_bytes(record, "little")
            source, target = set(), set()
            for bit in range(21, 56):
                if (value >> bit) & 1:
                    if bit in LINK_SOURCE_BITS:
                        source.update(LINK_SOURCE_BITS[bit])
                    elif bit in LINK_TARGET_BITS:
                        target.update(LINK_TARGET_BITS[bit])
            source_style, target_style = record[1] >> 2, record[2] & 31
            source_pos = "、".join(LINK_POSITIONS[p] for p in sorted(source)) or "不限"
            target_pos = "、".join(LINK_POSITIONS[p] for p in sorted(target)) or "不限"
            table[link_id] = {
                "id": link_id,
                "condition": bool((value >> 46) & 1),
                "source_style": source_style,
                "target_style": target_style,
                "source": "%s · %s" % (styles.get(source_style, source_style), source_pos),
                "target": "%s · %s" % (styles.get(target_style, target_style), target_pos),
                "name": "联动 %s" % link_id,
                "effect": "",
                "description": "",
            }
        if table:
            break
    if not table:
        raise ValueError("没有找到可用的 CoachLink.bin。")

    pair_template = {}
    for tid, template in templates.items():
        pair = (template.get("source_style"), template.get("target_style"))
        pair_template.setdefault(pair, template)

    for link_id, info in table.items():
        template = templates.get(link_id)
        if template is not None:
            info["name"] = template.get("label") or ("联动 %s" % link_id)
            info["effect"] = LINK_EFFECTS.get(int(template.get("effect", -1)), "")
            info["description"] = template.get("description") or ""
        else:
            match = pair_template.get((info["source_style"], info["target_style"]))
            if match is not None:
                info["effect"] = "%s（同类 %s）" % (
                    LINK_EFFECTS.get(int(match.get("effect", -1)), ""),
                    match.get("label") or ("联动 %s" % match.get("template_id")),
                )
    return table


def coach_link_text(link_id):

    info = coach_link_catalog().get(link_id)
    if info is None:
        return "联动 %s：表里没有定义" % link_id
    lines = [
        "名称：%s" % info["name"],
        "触发：核心 %s  →  关键 %s" % (info["source"], info["target"]),
        "效果：%s" % (info["effect"] or "未知（不在原生文本表里）"),
    ]
    if info["description"]:
        lines.append("说明：%s" % info["description"])
    if info["condition"]:
        lines.append("（双人联动）")
    return "\n".join(lines)


def coach_link_choices():

    catalog = coach_link_catalog()
    used, choices = set(), []
    for link_id in sorted(catalog):
        name = catalog[link_id]["name"]
        if name in used:
            name = "%s · %s" % (name, link_id)
        used.add(name)
        choices.append((name, link_id))
    return choices


'''

UI = r'''    def open_coach_links(self):

        path = self.path
        choices = coach_link_choices()
        by_name = dict(choices)
        by_id = {link_id: name for name, link_id in choices}

        with closing(database(path)) as conn:
            rows = conn.execute("SELECT coach_id, serial, json FROM coaches ORDER BY serial").fetchall()
        if not rows:
            raise ValueError("当前存档里没有已拥有的教练。")

        page = tk.Toplevel(self.root)
        page.title("替换心有灵犀")
        page.transient(self.root)
        page.geometry("1140x720")

        panel = ttk.Frame(page, padding=14)
        panel.pack(fill="both", expand=True)

        ttk.Label(panel, text="左侧选教练，右侧给 Link1 / Link2 换联动。只改存档 ability_id，不动 cpk。",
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

        tree = ttk.Treeview(left, columns=("coach", "serial", "link1", "link2"), show="headings", height=20)
        for column, title, width in (("coach", "教练", 200), ("serial", "实例", 110),
                                     ("link1", "Link1", 300), ("link2", "Link2", 300)):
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

        ttk.Label(right, text="Link 1", style="Section.TLabel").grid(row=0, column=0, sticky="w")
        first = ttk.Combobox(right, values=[name for name, _ in choices], state="readonly")
        first.grid(row=1, column=0, sticky="ew", pady=(4, 6))
        text1 = tk.Text(right, height=9, wrap="word")
        text1.grid(row=2, column=0, sticky="nsew")
        text1.configure(state="disabled")

        ttk.Label(right, text="Link 2", style="Section.TLabel").grid(row=3, column=0, sticky="w", pady=(14, 0))
        second = ttk.Combobox(right, values=[name for name, _ in choices], state="readonly")
        second.grid(row=4, column=0, sticky="ew", pady=(4, 6))
        text2 = tk.Text(right, height=9, wrap="word")
        text2.grid(row=5, column=0, sticky="nsew")
        text2.configure(state="disabled")

        footer = ttk.Frame(panel)
        footer.pack(fill="x", pady=(10, 0))

        status = tk.StringVar()
        ttk.Label(footer, textvariable=status, style="Muted.TLabel", wraplength=760).pack(side="left")

        items = {}

        def describe(_=None):

            for widget, combobox in ((text1, first), (text2, second)):
                link_id = by_name.get(combobox.get())
                body_text = coach_link_text(link_id) if link_id is not None else "未选择联动"
                widget.configure(state="normal")
                widget.delete("1.0", "end")
                widget.insert("1.0", body_text)
                widget.configure(state="disabled")

        def show(_=None):

            selection = tree.selection()
            if not selection:
                return
            entry = items[selection[0]]
            for combobox, slot in ((first, 2), (second, 3)):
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
            for combobox, slot in ((first, 2), (second, 3)):
                link_id = by_name.get(combobox.get())
                if link_id is not None and link_id != ids[slot]:
                    changes[slot] = link_id
            if not changes:
                status.set("联动没有变化。")
                return
            saved, backup = write_coach_links(path, entry["key"], ids, changes)
            entry["ids"] = list(saved["ability_id"])
            tree.item(selection[0], values=(tree.item(selection[0], "values")[0],
                                            entry["key"][1], entry["ids"][2], entry["ids"][3]))
            status.set("已保存并回读。备份 %s" % backup.name)

        for coach_id, serial, raw in rows:
            coach = json.loads(raw)
            ids = coach.get("ability_id")
            if not isinstance(ids, list) or len(ids) != 4:
                continue
            name = coach.get("name") or coach.get("name_en") or "未命名教练"
            item = tree.insert("", "end", values=(name, serial, ids[2], ids[3]))
            items[item] = {"key": (coach_id, serial), "ids": list(ids)}

        ttk.Button(footer, text="保存", command=save).pack(side="right", padx=(8, 0))
        ttk.Button(footer, text="刷新", command=lambda: (page.destroy(), self.run(self.open_coach_links))).pack(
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

i1 = text.index(START1)
j1 = text.index(END1)
i2 = text.index(START2)
j2 = text.index(END2)
if not (i1 < j1 < i2 < j2):
    raise SystemExit('marker order unexpected')

new = text[:i1] + HELPERS + text[j1:i2] + UI + text[j2:]
EDITOR.write_text(new, encoding='utf-8')
print('rewritten, length', len(new))
