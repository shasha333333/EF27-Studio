# -*- coding: utf-8 -*-
"""批次 2 GUI 冒烟：真卡完整编辑器 + 无变更早退 + update dry-run（不写盘）。

值全部从隔离现场动态读取，不再绑定 live 的 height/hair/俱乐部名。
"""
import json
import os
import sys
import tkinter as tk

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
APP = os.path.join(PROJ, 'app')
for path in (os.path.join(APP, 'lab'), APP):
    if path not in sys.path:
        sys.path.insert(0, path)

import main as M          # noqa: E402
import store              # noqa: E402

CARD = 89035477461110       # Frenkie：本工具创建的组件卡（左侧列表只列 tool_card）
OFFICIAL = 105835510494019  # 库里的官方卡：不得出现在列表/不可修改
IDENTITY = json.load(open(os.path.join(APP, 'data', 'identity-names.json'),
                          encoding='utf-8'))


def _label(mapping, value):
    return mapping.get(str(int(value)), '未知（%s）' % value)


def main():
    before = store.sha256(store.live_path())
    root = tk.Tk()
    root.withdraw()
    app = M.App(root)
    root.update()
    assert app.scope_var.get() == '全部'
    assert app.cards, '左侧列表为空'
    assert all(c.get('tool_card') for c in app.cards), '列表混入了非工具创建的卡'
    assert str(OFFICIAL) not in [c['id'] for c in app.cards]
    assert app._can_edit_card(CARD) is True
    assert app._can_edit_card(OFFICIAL) is False
    print('OK  TOOL_CARD_EDIT_ONLY：列表只含工具创建的卡，官方卡不可编辑')
    app.select_card(CARD, tab='data')
    root.update_idletasks()
    d = app._card_draft
    assert d is not None and d.mode == 'card' and d.card_id == CARD
    assert len(d.record) == 39 and len(d.apt) == 13 and len(d.abilities) == 26
    assert len(d.appearance) == 107
    # 身体 + 外观 107 已移到建模页（PhysicalEditor）；数据页只剩 36 记录 + 13 适性
    assert len(app.draft_editor.rows) == 49
    assert not any(k.startswith('appearance.') for k in app.draft_editor.rows)
    assert not any(k in ('record.height', 'record.weight', 'record.age')
                   for k in app.draft_editor.rows)
    physical = app.model_page.physical.rows
    assert len(physical) == 110
    assert sum(1 for k in physical if k.startswith('appearance.')) == 107
    assert all(k in physical for k in ('record.height', 'record.weight', 'record.age'))
    assert app.model_page.winfo_manager() == 'pack'
    assert len(app.model_page.model_rows) == 11
    print('OK  真卡完整编辑器：39/13/26/107 + 建模 11 项')

    assert app.draft_editor.rows['record.nation'].var.get() == \
        _label(IDENTITY['nations'], d.record['nation'])
    assert app.draft_editor.rows['record.club'].var.get() == \
        _label(IDENTITY['clubs'], d.record['club'])
    print('OK  身份名称映射（动态读取隔离现场）')

    # 无变更：必须走「没有修改」早退，不得进入 dry-run / 写盘
    shown = []
    orig_info = M.messagebox.showinfo
    M.messagebox.showinfo = lambda title, msg, **kw: shown.append((title, msg))
    try:
        app.apply_data()
    finally:
        M.messagebox.showinfo = orig_info
    root.update_idletasks()
    assert any('没有修改' in title for title, _msg in shown), shown
    assert before == store.sha256(store.live_path()), '无变更时 CPK 被写了'
    print('OK  无变更：GUI 显示「没有修改」，CPK 未变')

    # 有变更：dry-run 路径可执行，但用户取消 → 仍然不写盘
    d.record['height'] = int(d.record['height']) + (1 if int(d.record['height']) < 200 else -1)
    d.appearance['hair_color_r'] = (int(d.appearance['hair_color_r']) + 1) % 64
    M.messagebox.askyesno = lambda *a, **k: False
    app.apply_data()
    root.update_idletasks()
    assert before == store.sha256(store.live_path()), 'dry-run 取消了却写了 CPK'
    print('OK  真卡 update dry-run 路径可执行，CPK 无变化')
    root.destroy()
    print('\nBATCH2 GUI SMOKE PASSED')


if __name__ == '__main__':
    main()
