# -*- coding: utf-8 -*-
"""批次 1 GUI 冒烟（headless Tk，不写 cpk/存档/~mods）。

检查启动导航、左侧旧控件移除、普卡预填、建模页、枚举显示、身份预览。
"""
import os
import sys
import tkinter as tk

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
APP = os.path.join(PROJ, 'app')
for path in (os.path.join(APP, 'lab'), APP):
    if path not in sys.path:
        sys.path.insert(0, path)

from main import App          # noqa: E402
import draft as D             # noqa: E402


def main():
    root = tk.Tk()
    root.withdraw()
    app = App(root)
    root.update()
    assert app._right_mode == 'wizard', app._right_mode
    assert app.b_home.cget('text') == '首页'
    assert not hasattr(app, 'person_combo') and not hasattr(app, 'design_combo')
    assert app.b_add is None
    assert app.model_page.winfo_manager() == 'pack'
    print('OK  启动默认向导；左栏无旧配置控件；建模页已 pack')

    wizard = app.wizard_page
    wizard._apply_person(7511)
    root.update_idletasks()
    d = app._draft
    assert d.name == 'Lionel Messi'
    assert d.data_mode == 'base' and d.data_from == 7511
    assert d.record.get('height') == 170 and d.record.get('weight') == 67
    assert d.design_name == ''
    assert wizard.name_var.get() == 'Lionel Messi'
    print('OK  Messi：官方名 + 普卡数据 170/67 + 设计名空')

    app.after_wizard(d)
    root.update_idletasks()
    assert app._right_mode == 'edit'
    assert len(app.model_page.model_rows) == 11
    assert app.model_page.model_rows['neck_length'].var.get() != ''
    print('OK  完成后进入详情；建模页 11 项有值')

    wizard._show(2)
    root.update_idletasks()
    assert '卡面来源' in wizard.face_source_var.get()
    print('OK  汇总页有卡面来源检查：%s' % wizard.face_source_var.get())

    wizard._apply_person(None)
    root.update_idletasks()
    assert app._draft.name == ''
    assert app._draft.data_mode == 'default'
    wizard._show(2)
    root.update_idletasks()
    assert '缺失' in wizard.face_source_var.get()
    print('OK  新建 Person：名字为空、数据默认档、卡面来源缺失有提示')

    app.draft_editor.load(D.from_person(7511, 0x50))
    root.update_idletasks()
    expected = {
        'record.foot': '左脚', 'record.wf_acc': '普通', 'record.wf_usage': '很少',
        'record.form': '稳定', 'apt.CF': '熟练', 'record.hand': '右手',
        'record.nat_card': '否',
    }
    for key, label in expected.items():
        row = app.draft_editor.rows[key]
        assert row.var.get() == label, (key, row.var.get(), label)
    print('OK  枚举显示：惯用脚/弱足/状态/适性/惯用手/国家队卡')
    root.destroy()
    print('\nGUI SMOKE PASSED')


if __name__ == '__main__':
    main()
