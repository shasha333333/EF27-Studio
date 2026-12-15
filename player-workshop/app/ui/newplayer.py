# -*- coding: utf-8 -*-
"""新建球员向导页（三步）：① 检索 → ② 身份策略 → ③ 汇总确认。

**嵌入主窗口右侧**（2026-12-13 用户改）：不是独立窗口；右侧内容区在
「向导页」与「草稿编辑页（数据/建模/卡面 Notebook）」之间切换，见 main.py 的
`show_wizard()/show_edit()`。全程只有一个主窗口。

职责边界：
  · 向导只做 **Person 检索 + 身份配置**；数据 / 头模 / 外观编辑器都在编辑页，不在这里；
  · 全程读写**同一个** `app._draft`（不复制、不重建、切步骤不重新初始化）；
  · 切走/切回不销毁草稿；不写 cpk / 存档 / ~mods；
  · agent / design_name / style 是草稿字段，主窗口（卡面/数据）与向导看到的是同一份；
  · 自动 agent 与 person 分配复用 lab.draft（`resolve_identity`），预览不占号、不登记。
"""
import tkinter as tk
from tkinter import messagebox, ttk

import config
import draft as D
import store
import textutil
from core.common import MUTED, OK, WARN
from ui import fields_editor as fe


class WizardPage(ttk.Frame):
    STEPS = ('① 检索', '② 身份策略', '③ 汇总确认')

    def __init__(self, parent, app):
        super().__init__(parent, padding=(12, 10))
        self.app = app
        self._taken = None
        self._usage = None
        self._rows = []
        self._step = 0
        self.draft = getattr(app, '_draft', None)

        self._build()
        if self.draft is not None:
            self._sync_from_draft()
        self._show(0)

    def open(self):
        """主窗口切到向导页时调用：复用草稿；没有就建空壳；恢复上次检索。"""
        if getattr(self.app, '_draft', None) is None:
            style = 0x50
            try:
                style = self.app._design_style()
            except Exception:                     # noqa: BLE001
                style = 0x50
            self.app._draft = D.Draft(
                created=D.time.strftime('%Y-%m-%dT%H:%M:%S'),
                style=style, name='', short='', agent_mode='auto')
        self.draft = self.app._draft
        self._sync_from_draft()
        if self.draft.search.get('query'):
            self.query.set(self.draft.search['query'])
            if not self.results.get_children():
                try:
                    self.search()
                except Exception:             # noqa: BLE001
                    pass
        self._show(0)
        self.status.set('向导：改的是内存草稿（未写盘）')

    def on_draft_discarded(self):
        """主窗口丢弃草稿后清空本页（不重建，只是清显示）。"""
        self.draft = None
        self._rows = []
        self._taken = None
        self._usage = None
        self.results.delete(*self.results.get_children())
        self.query.set('')
        self.search_status.set('')
        self.pick_status.set('先检索球员')
        self._show(0)

    def _ensure_draft(self):
        if self.app._draft is None:
            self.open()
        self.draft = self.app._draft
        return self.draft

    # ---------------------------------------------------------------- 骨架
    def _build(self):
        head = ttk.Frame(self, padding=(12, 10, 12, 4))
        head.pack(fill='x')
        self.step_vars = []
        for i, text in enumerate(self.STEPS):
            var = tk.StringVar(value=text)
            ttk.Label(head, textvariable=var, font=('Microsoft YaHei UI', 10, 'bold')
                      ).pack(side='left', padx=(0, 18))
            self.step_vars.append(var)
        ttk.Label(head, text='（向导只定身份；数据/头模/外观在主场窗口改）',
                  foreground=MUTED).pack(side='right')

        self.body = ttk.Frame(self, padding=12)
        self.body.pack(fill='both', expand=True)
        self.pages = [ttk.Frame(self.body) for _ in self.STEPS]
        for page in self.pages:
            page.place(relx=0, rely=0, relwidth=1, relheight=1)

        self._build_step1(self.pages[0])
        self._build_step2(self.pages[1])
        self._build_step3(self.pages[2])

        foot = ttk.Frame(self, padding=(12, 6, 12, 10))
        foot.pack(fill='x')
        self.b_prev = ttk.Button(foot, text='上一步', command=self._prev)
        self.b_prev.pack(side='left')
        self.b_next = ttk.Button(foot, text='下一步', style='Accent.TButton',
                                 command=self._next)
        self.b_next.pack(side='left', padx=6)
        self.b_finish = ttk.Button(foot, text='完成配置', style='Accent.TButton',
                                   command=self._finish)
        self.b_finish.pack(side='left', padx=6)
        ttk.Button(foot, text='关闭', command=self._close).pack(side='right')
        ttk.Button(foot, text='丢弃草稿', command=self.app.discard_draft).pack(
            side='right', padx=6)
        self.status = tk.StringVar(value='')
        ttk.Label(foot, textvariable=self.status, foreground=MUTED).pack(
            side='right', padx=10)

    # ---------------------------------------------------------------- ① 检索
    def _build_step1(self, page):
        ttk.Label(page, text='检索球员：输入名字 / 14 位卡号 / person 号',
                  font=('Microsoft YaHei UI', 10, 'bold')).pack(anchor='w')
        row = ttk.Frame(page)
        row.pack(fill='x', pady=(6, 4))
        self.query = tk.StringVar()
        entry = ttk.Entry(row, textvariable=self.query, width=36)
        entry.pack(side='left')
        entry.bind('<Return>', lambda e: self.search())
        ttk.Button(row, text='检索', command=self.search).pack(side='left', padx=6)
        ttk.Label(row, text='例：MESSI / 7511 / 89059368115543', foreground=MUTED).pack(
            side='left', padx=6)

        self.search_status = tk.StringVar(value='')
        ttk.Label(page, textvariable=self.search_status, wraplength=1020,
                  justify='left').pack(anchor='w', pady=(2, 4))

        wrap = ttk.Frame(page)
        wrap.pack(fill='both', expand=True, pady=(2, 4))
        self.results = ttk.Treeview(wrap, columns=('p', 'name', 'n', 'designs'),
                                    show='headings', selectmode='browse', height=12)
        for col, text, width in (('p', 'Person', 90), ('name', '名字', 240),
                                 ('n', '卡数', 60), ('designs', '设计', 520)):
            self.results.heading(col, text=text)
            self.results.column(col, width=width,
                                anchor='center' if col in ('p', 'n') else 'w')
        bar = ttk.Scrollbar(wrap, orient='vertical', command=self.results.yview)
        self.results.configure(yscrollcommand=bar.set)
        self.results.pack(side='left', fill='both', expand=True)
        bar.pack(side='left', fill='y')
        self.results.bind('<<TreeviewSelect>>', lambda e: self._pick_result())
        self.results.bind('<Double-1>', lambda e: self._pick_result())

        self.pick_status = tk.StringVar(
            value='选中一行 → 用这个 Person 预填（未命中也可以继续新建）')
        ttk.Label(page, textvariable=self.pick_status, foreground=MUTED,
                  wraplength=1020, justify='left').pack(anchor='w')

    def search(self):
        raw = (self.query.get() or '').strip()
        if not raw:
            return
        self.search_status.set('检索中…')
        self.update_idletasks()
        try:
            if raw.isdigit():
                n = int(raw)
                person = n & 0xFFFFFFF if n > 0xFFFFFFF else n
                cards = store.person_cards(person)
                name = store.names_table().get(str(person), '')
                if not name and cards:
                    name = cards[0].get('name') or ''
                rows = [{'person': person, 'name': name, 'cards': cards}]
            else:
                rows = [{'person': p['person'], 'name': p['name'], 'cards': p['cards']}
                        for p in store.find_people(raw)]
        except Exception as exc:              # noqa: BLE001
            self.search_status.set('检索失败：%s' % exc)
            return
        self._rows = rows
        self.results.delete(*self.results.get_children())
        for row in rows:
            designs = sorted({store.design_label(c['style']) for c in row['cards']})
            self.results.insert('', 'end', values=(
                row['person'], row['name'] or '?', len(row['cards']),
                '、'.join(designs) or '—'))
        if not rows:
            self.search_status.set('没有找到任何球员；可以直接按「新建 Person」继续（下一步选新建）')
            self._apply_person(None)
            return
        if len(rows) == 1:
            if not rows[0]['cards']:
                self.search_status.set('没有这个 Person（%d）—— 可以按「新建 Person」继续'
                                       % rows[0]['person'])
            else:
                self.search_status.set('找到 1 个 Person，已自动选中。')
            self.results.selection_set(self.results.get_children()[0])
            self._pick_result()
        else:
            self.search_status.set('找到 %d 个，选中一行。' % len(rows))

    def _pick_result(self):
        sel = self.results.selection()
        if not sel:
            return
        index = self.results.index(sel[0])
        if index >= len(self._rows):
            return
        self._apply_person(self._rows[index]['person'])

    def _apply_person(self, person):
        if person is None:
            self.draft.search = {'query': (self.query.get() or '').strip(), 'hit': False,
                                 'person': None, 'name': '', 'cards': []}
            self.draft.person_mode = 'new'
            D.reset_person_data(self.draft)
            self.pick_status.set('没有命中：按「新建 Person」继续（号段 %d..%d）'
                                 % config.person_range())
        else:
            raw = (self.query.get() or '').strip()
            self.draft = D.apply_person(self.draft, person, style=self.draft.style, query=raw)
            hit = bool(self.draft.search.get('hit'))
            if hit:
                base = store.base_card(person, ids=D.tables()['ids'])
                if base:
                    src = '普卡数据 %d' % base
                else:
                    src = '没有普卡：请在“数据来源”里明确选特殊卡或默认档'
                self.pick_status.set(
                    '已存在 Person（%d · %s）；%s；外观 %s / 存档 %s'
                    % (person, self.draft.search.get('name') or '?', src,
                       self.draft.appearance_from, self.draft.save_from))
            else:
                self.pick_status.set('没有这个 Person：按「新建 Person」继续。')
        self.app._draft = self.draft
        self._sync_from_draft()
        self._sync_identity()
        self.app.refresh_draft_summary()
        self.status.set('草稿已更新（内存，未写盘）')

    # ---------------------------------------------------------------- ② 身份策略
    def _build_step2(self, page):
        ttk.Label(page, text='身份策略：检索结果只读，最终怎么建由你决定',
                  font=('Microsoft YaHei UI', 10, 'bold')).pack(anchor='w')

        self.search_line = tk.StringVar(value='检索结果：—')
        ttk.Label(page, textvariable=self.search_line).pack(anchor='w', pady=(6, 8))

        name_row = ttk.Frame(page)
        name_row.pack(fill='x', pady=2)
        ttk.Label(name_row, text='球员名字', width=10).pack(side='left')
        self.name_var = tk.StringVar()
        self.name_entry = ttk.Entry(name_row, textvariable=self.name_var, width=36)
        self.name_entry.pack(side='left')
        self.name_entry.bind('<KeyRelease>', lambda e: self._name_changed())
        ttk.Label(name_row, text='检索词只用于查找；这里是最终名字（内部自动转 ASCII）',
                  foreground=MUTED).pack(side='left', padx=6)

        short_row = ttk.Frame(page)
        short_row.pack(fill='x', pady=2)
        ttk.Label(short_row, text='短名', width=10).pack(side='left')
        self.short_var = tk.StringVar()
        self.short_entry = ttk.Entry(short_row, textvariable=self.short_var, width=24)
        self.short_entry.pack(side='left')
        self.short_entry.bind('<KeyRelease>', lambda e: self._short_changed())
        ttk.Label(short_row, text='默认取名字大写前 20 位，可改',
                  foreground=MUTED).pack(side='left', padx=6)

        data_row = ttk.Frame(page)
        data_row.pack(fill='x', pady=2)
        ttk.Label(data_row, text='数据来源', width=10).pack(side='left')
        self.data_source = tk.StringVar()
        self.data_combo = ttk.Combobox(data_row, textvariable=self.data_source,
                                       width=44, state='readonly')
        self.data_combo.pack(side='left')
        self.data_combo.bind('<<ComboboxSelected>>', lambda e: self._data_source_changed())
        self.data_note = tk.StringVar(value='')
        ttk.Label(page, textvariable=self.data_note, foreground=MUTED,
                  wraplength=1020, justify='left').pack(anchor='w', pady=(0, 2))

        self.mode = tk.StringVar(value='reuse')
        self.rb_reuse = ttk.Radiobutton(page, text='复用已有 Person', value='reuse',
                                        variable=self.mode, command=self._mode_changed)
        self.rb_reuse.pack(anchor='w')
        self.rb_new = ttk.Radiobutton(page, text='新建 Person（号段内首个空号）',
                                      value='new', variable=self.mode,
                                      command=self._mode_changed)
        self.rb_new.pack(anchor='w')

        self.person_line = tk.StringVar(value='最终 Person：—')
        ttk.Label(page, textvariable=self.person_line).pack(anchor='w', pady=(8, 2))
        self.id_line = tk.StringVar(value='预计卡号：—')
        ttk.Label(page, textvariable=self.id_line).pack(anchor='w')

        box = ttk.LabelFrame(page, text='身份字段（与数据页/卡面共用同一份草稿）', padding=8)
        box.pack(fill='x', pady=(10, 0))

        agent_row = ttk.Frame(box)
        agent_row.pack(fill='x', pady=2)
        ttk.Label(agent_row, text='agent', width=10).pack(side='left')
        self.agent_mode = tk.StringVar(value='auto')
        ttk.Radiobutton(agent_row, text='自动', value='auto', variable=self.agent_mode,
                        command=self._agent_changed).pack(side='left')
        ttk.Radiobutton(agent_row, text='手动', value='manual', variable=self.agent_mode,
                        command=self._agent_changed).pack(side='left', padx=(0, 8))
        self.agent_entry = ttk.Entry(agent_row, width=8, justify='center')
        self.agent_entry.pack(side='left')
        self.agent_entry.bind('<KeyRelease>', lambda e: self._agent_changed())

        design_row = ttk.Frame(box)
        design_row.pack(fill='x', pady=2)
        ttk.Label(design_row, text='设计', width=10).pack(side='left')
        self.design = tk.StringVar()
        self.design_combo = ttk.Combobox(design_row, textvariable=self.design,
                                         state='readonly', width=14,
                                         values=[label for label, _st in
                                                 D.design_choices(D.NEW_CARD_DESIGNS)])
        self.design_combo.pack(side='left')
        self.design_combo.bind('<<ComboboxSelected>>', lambda e: self._design_changed())

        name_row = ttk.Frame(box)
        name_row.pack(fill='x', pady=2)
        ttk.Label(name_row, text='设计名', width=10).pack(side='left')
        self.design_name = tk.StringVar()
        entry = ttk.Entry(name_row, textvariable=self.design_name, width=52)
        entry.pack(side='left')
        entry.bind('<KeyRelease>', lambda e: self._design_name_changed())
        ttk.Label(name_row, text='（VD 类型文字，ASCII ≤44）', foreground=MUTED).pack(
            side='left', padx=6)

        ttk.Button(page, text='刷新分配预览', command=self._sync_identity).pack(
            anchor='w', pady=(8, 0))
        self.ident_note = tk.StringVar(value='')
        ttk.Label(page, textvariable=self.ident_note, foreground=MUTED,
                  wraplength=1020, justify='left').pack(anchor='w')

    def _mode_changed(self):
        self.draft.person_mode = self.mode.get()
        self._sync_identity()

    def _agent_changed(self):
        self.draft.agent_mode = self.agent_mode.get()
        raw = (self.agent_entry.get() or '').strip()
        if raw:
            if raw.isdigit():
                self.draft.agent = int(raw)
            else:
                self.ident_note.set('agent 要填数字')
                return
        self._sync_identity()

    def _design_changed(self):
        label = self.design.get()
        for text, style in D.design_choices():
            if text == label:
                D.apply_design(self.draft, style)
                break
        self._sync_from_draft()
        self._sync_identity()

    def _design_name_changed(self):
        text = (self.design_name.get() or '').strip()
        self.draft.design_name = text
        self.draft.sources['design_name'] = 'user'
        self.draft.dirty = True
        self.app.refresh_draft_summary()

    def _name_changed(self):
        name = (self.name_var.get() or '').strip()
        self.draft.name = name
        self.draft.sources['name'] = 'user'
        if name:
            auto = name.upper()[:20]
            if not (self.short_var.get() or '').strip() or \
                    self.draft.sources.get('short') != 'user':
                self.short_var.set(auto)
                self.draft.short = auto
                self.draft.sources['short'] = 'person_card'
        self.draft.dirty = True
        self.app.refresh_draft_summary()

    def _short_changed(self):
        short = (self.short_var.get() or '').strip()
        self.draft.short = short
        self.draft.sources['short'] = 'user'
        self.draft.dirty = True
        self.app.refresh_draft_summary()

    def _refresh_data_sources(self):
        """数据来源下拉：有普卡就锁普卡；没有普卡才允许明确选特殊卡/默认档。"""
        d = self.draft
        if not d:
            return
        person = d.search.get('person') if d.search.get('hit') else None
        base = store.base_card(person, ids=D.tables()['ids']) if person else None
        choices = {}
        if base:
            choices['普卡 %d（推荐，数据来源）' % base] = base
            self.data_combo.configure(values=list(choices), state='disabled')
            self.data_source.set(list(choices)[0])
            self.data_note.set('数据来源：普卡 %d；不会用特殊卡替代。' % base)
        else:
            choices['默认数据档'] = None
            for card in (d.search.get('cards') or []):
                cid = int(card['card_id'])
                if person and cid == int(person):
                    continue
                label = '特殊卡 %d · %s · OVR %s' % (
                    cid, store.design_label(card.get('style')), card.get('ovr') or '?')
                choices[label] = cid
            self.data_combo.configure(values=list(choices), state='readonly')
            if d.data_mode == 'special' and d.data_from in choices.values():
                for label, cid in choices.items():
                    if cid == d.data_from:
                        self.data_source.set(label)
                        break
            else:
                self.data_source.set('默认数据档')
            self.data_note.set('没有普卡：请选择「特殊卡」作为数据来源，或使用默认数据档；'
                               '不会静默替代。')
        self._data_choices = choices

    def _data_source_changed(self):
        if not self.draft:
            return
        label = self.data_source.get()
        card_id = getattr(self, '_data_choices', {}).get(label)
        try:
            D.set_data_source(self.draft, card_id)
        except Exception as exc:              # noqa: BLE001
            self.data_note.set('数据来源切换失败：%s' % exc)
            return
        self._sync_from_draft()
        self._sync_identity()
        self.status.set('数据来源已切换：%s（只改数据，不改外观/存档/卡面）' % label)
        self.app.refresh_draft_summary()

    def _sync_identity(self):
        if self.draft.person_mode == 'reuse' and not self.draft.search.get('hit'):
            self.draft.person_mode = 'new'
            self.mode.set('new')
        if self._taken is None:
            try:
                self._taken = set(store.taken_ids())
                self._usage = store.agent_usage()
            except Exception as exc:          # noqa: BLE001
                self.ident_note.set('读 cpk 失败：%s' % exc)
                return
        try:
            res = D.resolve_identity(self.draft, taken=self._taken, usage=self._usage)
        except Exception as exc:              # noqa: BLE001
            self.person_line.set('最终 Person：分配失败')
            self.id_line.set('预计卡号：—')
            self.ident_note.set('分配失败：%s' % exc)
            return
        self.person_line.set('最终 Person：%s（%s）'
                             % (res['person'], '复用已有' if self.draft.person_mode == 'reuse'
                                else '新建'))
        self.id_line.set('预计卡号：%s' % (res['card_id'] if res.get('person') else '—'))
        self.ident_note.set('分配结果仅供预览（不占号、不登记）；生成时第 7 步会重新校验冲突')
        self.app.refresh_draft_summary()

    # ---------------------------------------------------------------- ③ 汇总
    def _build_step3(self, page):
        ttk.Label(page, text='汇总确认（只确认配置，不写盘）',
                  font=('Microsoft YaHei UI', 10, 'bold')).pack(anchor='w')
        # height=1：靠 fill/expand 铺满汇总页，不在窗口放大后留一条窄画布
        self.summary = fe.ScrollFrame(page, height=1)
        self.summary.pack(fill='both', expand=True, pady=(6, 0))
        self.summary_text = tk.Text(self.summary.body, wrap='word', height=30,
                                    bg='#1c1f27', fg='#e6e8ee', relief='flat',
                                    insertbackground='#e6e8ee')
        self.summary_text.pack(fill='both', expand=True)
        self.summary_text.configure(state='disabled')

        src_box = ttk.LabelFrame(page, text='卡面来源检查（真正生成前必须可解析）',
                                 padding=(8, 4))
        src_box.pack(fill='x', pady=(6, 0))
        self.face_source_var = tk.StringVar(value='')
        ttk.Label(src_box, textvariable=self.face_source_var, foreground=WARN,
                  wraplength=1020, justify='left').pack(anchor='w')
        src_row = ttk.Frame(src_box)
        src_row.pack(fill='x', pady=(4, 0))
        ttk.Button(src_row, text='去卡面页补图', command=self._go_face_page).pack(
            side='left')
        self.face_card = tk.StringVar()
        self.face_card_combo = ttk.Combobox(src_row, textvariable=self.face_card,
                                            width=42, state='readonly')
        self.face_card_combo.pack(side='left', padx=6)
        self.face_card_btn = ttk.Button(src_row, text='用此卡作卡面来源',
                                        command=self._apply_face_source)
        self.face_card_btn.pack(side='left')
        self.face_card_note = tk.StringVar(value='')
        ttk.Label(src_box, textvariable=self.face_card_note, foreground=MUTED,
                  wraplength=1020, justify='left').pack(anchor='w', pady=(2, 0))

    def _go_face_page(self):
        """从汇总直接去卡面页补图；先把身份预览落回草稿。"""
        if not self.draft:
            return
        self._sync_identity()
        self.app._draft = self.draft
        self.app.select_draft()
        self.app.show_edit(select='face')

    def _apply_face_source(self):
        if not self.draft:
            return
        card_id = getattr(self, '_face_choices', {}).get(self.face_card.get())
        if card_id is None:
            self.face_card_note.set('先在列表里选一张有卡面资源的卡')
            return
        D.set_art_source(self.draft, card_id)
        self.face_card_note.set('已指定卡面来源卡 %d；T3 会优先用存档来源卡（若已设置）' % card_id)
        self._refresh_summary()
        self.app.refresh_draft_summary()

    def _summary(self):
        d = self.draft
        rows = []
        rows.append('球员：%s / %s   设计 %s   agent %s'
                    % (d.name or '—', d.short or '—',
                       self._design_label(d.style), d.agent or '—'))
        if d.search.get('hit'):
            rows.append('检索结果：已存在 Person (%s · %s)'
                        % (d.search.get('person'), d.search.get('name') or '?'))
        else:
            rows.append('检索结果：未命中（将新建 Person）')
        rows.append('最终策略：%s' % ('复用已有' if d.person_mode == 'reuse' else '新建'))
        rows.append('最终 Person：%s' % (d.person_final or '—'))
        card_id = self.app._draft_id() if d.agent and d.person_final else 0
        rows.append('预计卡号：%s' % (card_id or '—'))
        rows.append('')
        rows.append('数据来源：')
        if d.data_mode == 'special' and d.data_from:
            rows.append('  数据卡（用户明确选择的特殊卡）：%s' % d.data_from)
        elif d.data_mode == 'base' and d.data_from:
            rows.append('  普卡：%s' % d.data_from)
        else:
            rows.append('  默认数据档（没有普卡）')
        rows.append('  外观来源卡：%s（%s）'
                    % (d.appearance_from or '—', d.appearance_mode))
        rows.append('  存档来源卡：%s（%s）' % (d.save_from or '—', d.save_mode))
        rows.append('  卡面来源卡：%s（用户图片优先）' % (d.art_from or '—'))
        rows.append('  设计名：%s' % (d.design_name or '（空）'))
        rows.append('')
        rows.append('数据：记录 %d / 适性 %d / 能力 %d / 技能 %d / Com %d'
                    % (len(d.record), len(d.apt), len(d.abilities),
                       len(d.skills), len(d.com)))
        rows.append('用户修改：%d 项' % D.count_user_edits(d))
        face = d.face or {}
        rows.append('建模：头模 %s / 源 agent %s%s / 外观档 %s / 建模参数 %d 项'
                    % (face.get('group') or '未选',
                       face.get('source_agent') or '—',
                       '（注入未实现）' if face else '',
                       d.appearance_mode, len(D.MODEL_KEYS)))
        warnings = D.validate_draft(d, taken=self._taken, usage=self._usage).get('warnings') or []
        if warnings:
            rows.append('')
            rows.append('提醒：' + '；'.join(warnings[:4]))
        rows.append('')
        rows.append('下一步：点「完成配置」只把设置留在内存草稿；真正出卡用「确认出卡」。')
        return '\n'.join(rows)

    def _refresh_summary(self):
        self.summary_text.configure(state='normal')
        self.summary_text.delete('1.0', 'end')
        self.summary_text.insert('end', self._summary())
        self.summary_text.configure(state='disabled')
        self._refresh_face_source()

    def _refresh_face_source(self):
        d = self.draft
        if not d:
            return
        kind, cid = D.card_face_source(d)
        if kind == 'user-images':
            self.face_source_var.set('卡面来源：已有用户图片（%d 层），T3 会直接排版。'
                                     % len(d.images or {}))
            self.face_card_combo.configure(state='disabled')
            self.face_card_btn.configure(state='disabled')
            self.face_card_note.set('')
            return
        if kind == 'card':
            src = '存档来源卡 %d' % d.save_from if d.save_from else '卡面来源卡 %d' % cid
            self.face_source_var.set('卡面来源：%s；T3 会用它出五层图。' % src)
            if d.save_from:
                self.face_card_note.set('当前 T3 优先使用存档来源卡；若要换卡面来源，'
                                        '请在卡面页处理，避免混用来源。')
            else:
                self.face_card_note.set('')
        else:
            self.face_source_var.set('卡面来源缺失：没有用户图片，也没有可借的卡面来源卡；'
                                     '直接出卡会在 T3 失败。')
            self.face_card_note.set('请点「去卡面页补图」，或在下面明确选择一张已有卡作来源。')
        choices = {}
        for card in (d.search.get('cards') or []):
            cid2 = int(card['card_id'])
            label = '%d · %s · OVR %s' % (
                cid2, store.design_label(card.get('style')), card.get('ovr') or '?')
            choices[label] = cid2
        self._face_choices = choices
        self.face_card_combo.configure(values=list(choices),
                                       state='readonly' if choices else 'disabled')
        if choices and not self.face_card.get():
            self.face_card.set(list(choices)[0])
        if not choices:
            self.face_card.set('')
        self.face_card_btn.configure(state='normal' if choices else 'disabled')

    # ---------------------------------------------------------------- 步骤切换
    def _show(self, step):
        self._step = max(0, min(step, len(self.pages) - 1))
        for i, page in enumerate(self.pages):
            if i == self._step:
                page.lift()
            for j, var in enumerate(self.step_vars):
                var.set(('▶ ' if j == i else '') + self.STEPS[j])
        self.b_prev.configure(state='normal' if self._step else 'disabled')
        self.b_next.configure(state='normal' if self._step < len(self.pages) - 1
                              else 'disabled')
        self.b_finish.configure(state='normal' if self._step == len(self.pages) - 1
                                else 'disabled')
        if self._step == 1:
            self._sync_identity()
        if self._step == 2:
            self._refresh_summary()

    def _next(self):
        if self._step == 0 and not self.draft.search.get('query'):
            self.status.set('先检索一个球员（或直接填 person 号）')
            return
        if self._step == 1:
            name = (self.name_var.get() or '').strip()
            if not name:
                self.status.set('先填球员名字（选择 Person 后确认，或新建 Person 时输入）')
                self.name_entry.focus_set()
                return
            name = textutil.ascii_name(name, 'PLAYER')
            self.name_var.set(name)
            if not getattr(self.draft, 'style_touched', False):
                self.status.set('请先在“设计”下拉里明确选择一个 Style')
                return
        self._show(self._step + 1)

    def _prev(self):
        self._show(self._step - 1)

    # ---------------------------------------------------------------- 双向同步
    def _design_label(self, style):
        for label, value in D.design_choices():
            if value == style:
                return label
        return '设计 %02d%02d' % (style >> 4, style & 0xF)

    def _sync_from_draft(self):
        """把草稿灌回控件（不触发写回）。"""
        d = self.draft
        if d.search.get('hit'):
            self.search_line.set('检索结果：已存在 Person (%s · %s)'
                                 % (d.search.get('person'), d.search.get('name') or '?'))
            self.rb_reuse.configure(state='normal')
        else:
            self.search_line.set('检索结果：未命中')
            self.rb_reuse.configure(state='disabled')
            if d.person_mode == 'reuse':
                d.person_mode = 'new'
        self.mode.set(d.person_mode)
        self.agent_mode.set(d.agent_mode or 'auto')
        if d.agent_mode == 'manual' and d.agent:
            self.agent_entry.delete(0, 'end')
            self.agent_entry.insert(0, str(d.agent))
        else:
            self.agent_entry.delete(0, 'end')
        self.name_var.set(d.name or '')
        self.short_var.set(d.short or '')
        allowed = D.design_choices(D.NEW_CARD_DESIGNS)
        allowed_labels = [label for label, _st in allowed]
        label = self._design_label(d.style)
        if label not in allowed_labels and allowed:
            # 新建卡只开放 EPIC/BT/ST；来源卡是别的设计时先落到 EPIC
            label = allowed_labels[0]
            D.apply_design(self.draft, allowed[0][1])
        self.design.set(label)
        self.design_name.set(d.design_name or '')
        self._refresh_data_sources()
        if d.person_final:
            self.person_line.set('最终 Person：%s' % d.person_final)

    def _finish(self):
        name = (self.name_var.get() or '').strip()
        if not name:
            messagebox.showwarning(
                '先填球员名字',
                '选择 Person 后请确认最终名字；新建 Person 直接输入名字即可（内部自动转 ASCII）。',
                parent=self)
            self.name_entry.focus_set()
            return
        name = textutil.ascii_name(name, 'PLAYER')
        self.name_var.set(name)
        if not getattr(self.draft, 'style_touched', False):
            messagebox.showwarning('先选设计',
                                   '请在“设计”下拉里明确选择一个 Style；'
                                   '设计不会从 Person/普卡/特殊卡继承。',
                                   parent=self)
            return
        self.draft.name = name
        self.draft.sources['name'] = 'user'
        self.draft.short = ((self.short_var.get() or '').strip()
                            or name.upper()[:20])
        self.draft.sources['short'] = 'user'
        self._sync_identity()
        self._push_to_app()
        self.app.show_edit(select='data')
        messagebox.showinfo(
            '配置已保存到草稿',
            '已把身份/数据配置写进内存草稿（未写 cpk / 存档 / ~mods）。\n\n'
            '右侧已切回草稿编辑页；真正出卡用「确认出卡」。',
            parent=self)

    def _push_to_app(self):
        try:
            self.app.agent_var.set(str(self.draft.agent or ''))
            self.app.design_var.set(self._design_label(self.draft.style))
        except Exception:                     # noqa: BLE001
            pass
        try:
            self.app.after_wizard(self.draft)
        except Exception:                     # noqa: BLE001
            import traceback
            traceback.print_exc()

    def _close(self):
        """返回编辑页（不销毁草稿）。"""
        self._push_to_app()
        self.app.show_edit()
