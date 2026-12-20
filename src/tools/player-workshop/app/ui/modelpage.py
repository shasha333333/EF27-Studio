# -*- coding: utf-8 -*-
"""建模区域（右页第三个页签）：头模 / 外观档 / 建模参数。

**架构约束（2026-12-13 用户定）**：本页不是另一套数据编辑器，而是 `draft.appearance`
的专用视图——

  · 建模 11 项 = `appearance.fields` 里的 MODEL_KEYS（颈长…腿长），不新增 `model` 字段；
  · 头模/外观选择只改同一个内存 Draft，不碰 cpk / 存档；
  · 切换头模不动外观字段；切换外观档按"整组覆盖"规则（先确认）；
  · 头模"自定义"只留占位，且界面明说**注入未实现**，不能伪装成已生效。
"""
import hashlib
import tkinter as tk
from tkinter import messagebox, ttk

import appearance
import draft as D
import faces as lab_faces
from core.common import FG, MUTED, OK, WARN
from ui import fields_editor as fe

SOURCE_TEXT = {'person_card': '人物卡', 'special': '特殊卡', 'card': '真卡',
               'default': '默认档', 'custom': '自定义', 'user': '已改', None: '未选'}


def _fingerprint(draft):
    """当前 107 字段 → 64 B 块 → 与 faces 变体同一口径的指纹。"""
    block = appearance.block_with_header(0, draft.style, draft.agent or 0)
    block = appearance.write(block, draft.appearance or {})
    return hashlib.sha1(block[8:]).hexdigest()[:8]


class ModelPage(ttk.Frame):
    """头模 / 外观 / 建模参数（全部读写同一个 Draft）。"""

    def __init__(self, parent, on_change=None):
        super().__init__(parent)
        self.draft = None
        self.on_change = on_change or (lambda *a: None)
        self._detail = None
        self._face_rows = {}
        self._variant_rows = {}
        self._loading = False

        head = ttk.Frame(self)
        head.pack(fill='x', pady=(0, 6))
        self.title_var = tk.StringVar(value='建模：未选择草稿或球员')
        ttk.Label(head, textvariable=self.title_var).pack(side='left')
        ttk.Button(head, text='重新枚举', command=self.reload).pack(side='right')

        cols = ttk.Frame(self)
        cols.pack(fill='both', expand=True)
        left = ttk.Frame(cols)
        left.pack(side='left', fill='y', padx=(0, 8))
        right = ttk.Frame(cols)
        right.pack(side='left', fill='both', expand=True)

        scroll = fe.ScrollFrame(left, height=1)
        scroll.pack(fill='both', expand=True)
        host = scroll.body
        self.host = host
        self._build_face(host)
        self._build_appearance(host)
        self._build_model(host)
        self._build_physical(right)

    # ---------------------------------------------------------------- 头模
    def _build_face(self, host):
        box = ttk.LabelFrame(host, text='头模（RealFace；同一个人可以有多份）', padding=8)
        box.pack(fill='x', pady=(0, 8))

        self.face_status = tk.StringVar(value='—')
        ttk.Label(box, textvariable=self.face_status, style='Muted.TLabel',
                  wraplength=880, justify='left').pack(anchor='w')

        wrap = ttk.Frame(box)
        wrap.pack(fill='x', pady=(4, 4))
        self.face_tree = ttk.Treeview(wrap, columns=('g', 'sa', 'src', 'hair', 'built'),
                                      show='headings', height=6, selectmode='browse')
        for col, text, width in (('g', '组', 60), ('sa', '源 agent', 70),
                                 ('src', '来源', 70), ('hair', '发丝', 50),
                                 ('built', '已打容器', 70)):
            self.face_tree.heading(col, text=text)
            self.face_tree.column(col, width=width, anchor='center')
        bar = ttk.Scrollbar(wrap, orient='vertical', command=self.face_tree.yview)
        self.face_tree.configure(yscrollcommand=bar.set)
        self.face_tree.pack(side='left', fill='x', expand=True)
        bar.pack(side='left', fill='y')
        self.face_tree.bind('<<TreeviewSelect>>', lambda e: self._show_face_target())

        tools = ttk.Frame(box)
        tools.pack(fill='x')
        ttk.Button(tools, text='选择此头模', command=self.pick_face).pack(side='left')
        ttk.Button(tools, text='自定义头模（占位）',
                   command=self._custom_face_placeholder).pack(side='left', padx=6)
        self.face_note = tk.StringVar(value='')
        ttk.Label(tools, textvariable=self.face_note, foreground=WARN,
                  style='Muted.TLabel').pack(side='left', padx=8)

        self.face_target = tk.StringVar(value='')
        ttk.Label(box, textvariable=self.face_target, style='Muted.TLabel',
                  wraplength=880, justify='left').pack(anchor='w', pady=(4, 0))

    def _custom_face_placeholder(self):
        if not self.draft:
            return
        messagebox.showinfo(
            '自定义头模（未实现）',
            '头模自定义/注入还没实现：\n\n'
            '· 现在只能选已有的 RealFace（官方 / 工坊包里的 SK_<person>..._Face）；\n'
            '· 真正落到卡上要等 `--face-from` + apply 重放 ~mods 那一步；\n'
            '· 这一版选了也不会写进 cpk，界面不会假装它生效。',
            parent=self)

    def _show_face_target(self):
        sel = self.face_tree.selection()
        row = self._face_rows.get(sel[0]) if sel else None
        if not row or not self.draft:
            self.face_target.set('')
            return
        agent = self.draft.agent or 0
        name = 'SK_%d%sv%04d_Face' % (self.draft.person_final or 0, row['group'], agent)
        container = 'PCFace_%dv%04d_P' % (self.draft.person_final or 0, agent)
        self.face_target.set(
            '源：%s（源 agent %d）→ 目标：%s / 容器 %s\n'
            '注意：目标名用的是本卡 agent（%d），不是源 agent（%d）；注入未实现，选中只记在草稿里。'
            % (row['name'], row['source_agent'], name, container,
               agent, row['source_agent']))

    def pick_face(self):
        if not self.draft:
            return
        sel = self.face_tree.selection()
        row = self._face_rows.get(sel[0]) if sel else None
        if not row:
            self.face_note.set('先选一行')
            return
        self.draft.face = {'mode': 'existing', 'group': row['group'],
                           'source_agent': row['source_agent'],
                           'source': row['source'], 'hair': row['hair'],
                           'target_name': 'SK_%d%sv%04d_Face'
                           % (self.draft.person_final or 0, row['group'],
                              self.draft.agent or 0),
                           'custom': None}
        self.draft.sources['face'] = 'user'
        self.draft.dirty = True
        self.face_note.set('已选择（仅草稿；未注入）')
        self.face_status.set(self._face_status_text())
        self.on_change('face')

    def _face_status_text(self):
        d = self.draft
        if not d:
            return '—'
        if not d.face:
            return '未选择头模'
        return ('当前：%s / 源 agent %d / %s%s（注入未实现，只记在草稿）'
                % (d.face.get('group'), d.face.get('source_agent') or 0,
                   SOURCE_TEXT.get(d.face.get('source'), d.face.get('source') or ''),
                   ' / 带发丝' if d.face.get('hair') else ''))

    # ---------------------------------------------------------------- 外观
    def _build_appearance(self, host):
        box = ttk.LabelFrame(host, text='外观表（PlayerAppearance 64 B / 107 字段）', padding=8)
        box.pack(fill='x', pady=(0, 8))

        self.app_status = tk.StringVar(value='—')
        ttk.Label(box, textvariable=self.app_status, style='Muted.TLabel',
                  wraplength=880, justify='left').pack(anchor='w')

        mode_row = ttk.Frame(box)
        mode_row.pack(fill='x', pady=(4, 2))
        self.app_mode = tk.StringVar(value='custom')
        for value, text in (('person_card', '人物卡外观'), ('default', '默认外观档'),
                            ('custom', '自定义（保留当前值）')):
            ttk.Radiobutton(mode_row, text=text, value=value, variable=self.app_mode,
                            command=self._mode_changed).pack(side='left', padx=(0, 12))

        wrap = ttk.Frame(box)
        wrap.pack(fill='x', pady=(2, 4))
        self.var_tree = ttk.Treeview(wrap, columns=('key', 'cnt', 'design', 'rep'),
                                     show='headings', height=5, selectmode='browse')
        for col, text, width in (('key', '指纹', 80), ('cnt', '关联卡', 56),
                                 ('design', '设计', 220), ('rep', '代表卡', 130)):
            self.var_tree.heading(col, text=text)
            self.var_tree.column(col, width=width,
                                 anchor='center' if col in ('key', 'cnt') else 'w')
        bar = ttk.Scrollbar(wrap, orient='vertical', command=self.var_tree.yview)
        self.var_tree.configure(yscrollcommand=bar.set)
        self.var_tree.pack(side='left', fill='x', expand=True)
        bar.pack(side='left', fill='y')

        tools = ttk.Frame(box)
        tools.pack(fill='x')
        ttk.Button(tools, text='应用选中外观', command=self.apply_selected_variant).pack(
            side='left')
        self.app_note = tk.StringVar(value='')
        ttk.Label(tools, textvariable=self.app_note, foreground=MUTED,
                  style='Muted.TLabel').pack(side='left', padx=8)

    def _mode_changed(self):
        if self._loading or not self.draft:
            return
        mode = self.app_mode.get()
        if mode == 'custom':
            self.draft.appearance_mode = 'custom'
            self.app_note.set('自定义：保留当前 107 字段，不覆盖')
            self._refresh_app_status()
            return
        if mode == 'default':
            if not messagebox.askyesno(
                    '切换外观档', '把外观整组换成「默认外观档」？\n\n'
                    '会覆盖当前 107 字段（含你改过的项）。', parent=self):
                self.app_mode.set(self.draft.appearance_mode)
                return
            self.draft.appearance = appearance.read(appearance.default_block())
            self.draft.appearance_mode = 'default'
            self.draft.appearance_from = None
            for key in self.draft.appearance:
                self.draft.sources['appearance.' + key] = 'default'
            self.draft.dirty = True
            self.app_note.set('已换成默认外观档')
            self._refresh_model_rows()
            self.on_change('appearance')
            self._refresh_app_status()
            return

    def apply_selected_variant(self):
        if not self.draft:
            return
        sel = self.var_tree.selection()
        item = self._variant_rows.get(sel[0]) if sel else None
        if not item:
            self.app_note.set('先在列表里选一套外观')
            return
        if not messagebox.askyesno(
                '切换外观档',
                '把外观整组换成「人物卡外观」%s？\n\n'
                '· 关联卡 %d 张，代表卡 %d\n'
                '· 会覆盖当前 107 字段（含你改过的项）'
                % (item['key'], item['count'], item['representative']), parent=self):
            return
        fields = lab_faces.appearance_fields(self.draft.person_final, item['key'])
        self.draft.appearance = dict(fields)
        self.draft.appearance_mode = 'person_card'
        self.draft.appearance_from = int(item['representative'])
        for key in self.draft.appearance:
            self.draft.sources['appearance.' + key] = 'person_card'
        self.draft.dirty = True
        self.app_mode.set('person_card')
        self.app_note.set('已换成人物卡外观 %s（代表卡 %d）' % (item['key'],
                                                             item['representative']))
        self._refresh_model_rows()
        self.on_change('appearance')
        self._refresh_app_status()

    def _refresh_app_status(self):
        d = self.draft
        if not d:
            self.app_status.set('—')
            return
        mode = SOURCE_TEXT.get(d.appearance_mode, d.appearance_mode)
        self.app_status.set('当前来源：%s（from_card %s）· 指纹 %s'
                            % (mode, d.appearance_from or '—', _fingerprint(d)))

    # ---------------------------------------------------------------- 建模参数
    def _build_model(self, host):
        box = ttk.LabelFrame(host, text='建模参数（= 外观 107 字段里的 body 前 11 项；唯一数据源）',
                             padding=8)
        box.pack(fill='x', pady=(0, 8))
        ttk.Label(box, text='这些就是 appearance.fields 的 neck_length … leg_length，'
                            '不另存一份 model；数据页/外观编辑器里不重复出现。',
                  style='Muted.TLabel', wraplength=880, justify='left').pack(anchor='w')
        grid = ttk.Frame(box)
        grid.pack(fill='x', pady=(4, 0))
        self.model_rows = {}
        soft = (D.appearance_ranges().get('ranges') or {})
        for i, key in enumerate(D.MODEL_KEYS):
            item = soft.get(key) or {}
            row = fe.IntRow(grid, D.MODEL_LABELS.get(key, key), key, 0, 0, 15,
                            self._write_model,
                            soft=(item.get('min'), item.get('max'))
                            if item.get('min') is not None else None,
                            width=4, row=i % 6)
            row.grid(row=i // 6, column=(i % 6) * 4, sticky='w', padx=(0, 6), pady=1)
            self.model_rows[key] = row
        self.model_note = tk.StringVar(value='')
        ttk.Label(box, textvariable=self.model_note, style='Muted.TLabel').pack(
            anchor='w', pady=(4, 0))

    def _write_model(self, key, value):
        if self._loading or not self.draft:
            return
        D.set_value(self.draft, 'appearance.' + key, value, 'user')
        self.draft.dirty = True
        self.model_note.set('%s = %d（来源：已改）' % (key, value))
        self._refresh_app_status()
        self.on_change('appearance.' + key)

    # ---------------------------------------------------------------- 身体 / 外观 107
    def _build_physical(self, host):
        """数据页移过来的「身体 3 项 + 外观 107 字段」；与建模参数同一份 Draft。"""
        box = ttk.LabelFrame(host, text='外观参数 · 107 字段', padding=8)
        box.pack(fill='both', expand=True)
        scroll = fe.ScrollFrame(box, height=1)
        scroll.pack(fill='both', expand=True)
        self._physical_scroll = scroll
        self.physical = fe.PhysicalEditor(scroll.body, on_change=self._on_physical)
        self.physical.pack(fill='both', expand=True)

    def _on_physical(self, path):
        self._refresh_app_status()
        self.on_change(path)

    def _refresh_model_rows(self):
        if not self.draft:
            return
        self._loading = True
        try:
            for key, row in self.model_rows.items():
                row.set(int((self.draft.appearance or {}).get(key) or 0),
                        D.source_of(self.draft, 'appearance.' + key))
            self.physical.load(self.draft)
        finally:
            self._loading = False

    # ---------------------------------------------------------------- 加载
    def load(self, draft):
        self.draft = draft
        self.physical.load(draft)
        self._detail = None
        self.face_tree.delete(*self.face_tree.get_children())
        self.var_tree.delete(*self.var_tree.get_children())
        self._face_rows.clear()
        self._variant_rows.clear()
        if draft is None:
            self.title_var.set('建模：未选择草稿或球员')
            self.face_status.set('先在左侧选择球员，或从首页新建球员')
            self.app_status.set('—')
            self.face_target.set('')
            self._loading = True
            for row in self.model_rows.values():
                row.set(0, 'default')
            self._loading = False
            return
        if draft.person_final is None:
            self.title_var.set('建模：先检索并选择 Person')
            self.face_status.set('还没有最终 Person：先在向导里选择 Person')
            self.app_status.set('—')
            self.face_target.set('')
            self._loading = True
            for row in self.model_rows.values():
                row.set(int((draft.appearance or {}).get(row.key) or 0),
                        D.source_of(draft, 'appearance.' + row.key))
            self._loading = False
            return
        self.title_var.set('建模：person %s · %s · agent %s'
                           % (draft.person_final or '?', draft.name or '?',
                              draft.agent or '?'))
        self._loading = True
        try:
            self.app_mode.set(draft.appearance_mode or 'custom')
        finally:
            self._loading = False
        self._refresh_model_rows()
        self._refresh_app_status()
        self.reload()

    def reload(self):
        self.face_tree.delete(*self.face_tree.get_children())
        self.var_tree.delete(*self.var_tree.get_children())
        self._face_rows.clear()
        self._variant_rows.clear()
        if not self.draft:
            self.face_status.set('未选择草稿或球员')
            return
        if self.draft.person_final is None:
            self.face_status.set('还没有最终 Person：先在向导里选择 Person')
            return
        try:
            self._detail = lab_faces.detail(self.draft.person_final)
        except Exception as exc:              # noqa: BLE001
            self.face_status.set('枚举失败：%s（可点“重新枚举”重试）' % exc)
            return
        det = self._detail
        for f in det['faces']:
            iid = self.face_tree.insert('', 'end', values=(
                f['group'], '%04d' % f['agent'],
                '官方' if f['source'] == 'official' else '工坊',
                '有' if f['hair'] else '', '有' if f['built'] else ''))
            self._face_rows[iid] = {'group': f['group'], 'source_agent': f['agent'],
                                    'source': f['source'], 'hair': f['hair'],
                                    'name': f['name']}
        for v in det['appearance']:
            iid = self.var_tree.insert('', 'end', values=(
                v['key'], v['count'], ','.join(v['designs']), v['representative']))
            self._variant_rows[iid] = v
        fc = det['face_count']
        self.face_status.set(
            'person %d · %d 张卡 · 头模 %d（官方 %d / 工坊 %d / 带发丝 %d / 已打容器 %d）'
            ' · 当前：%s'
            % (det['person'], det['cards'], len(det['faces']), fc['official'],
               fc['workshop'], fc['hair'], fc['built'], self._face_status_text()))
        if not det['faces']:
            self.face_status.set(
                'person %d · %d 张卡 · **没有真脸资源**（只能默认脸；GLB 自制头模另案）'
                % (det['person'], det['cards']))
