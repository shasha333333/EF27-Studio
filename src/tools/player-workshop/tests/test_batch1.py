# -*- coding: utf-8 -*-
"""批次 1 只读自测：不写 cpk / 存档 / ~mods。

覆盖：
  · 普卡选择与预填（Frenkie / Messi / Yamal）
  · strength_a/b 零基线默认 8/12
  · 新建 Person 跳过已存在 Person
  · 字段枚举映射（field-enums.json）
  · validate_draft 纯校验（不改 Draft 身份）
  · 特殊卡数据来源只改数据，不覆盖外观/存档/卡面
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
APP = os.path.join(PROJ, 'app')
for path in (os.path.join(APP, 'lab'), APP):
    if path not in sys.path:
        sys.path.insert(0, path)

import draft as D          # noqa: E402
import store               # noqa: E402


def check(cond, label, detail=''):
    if not cond:
        raise AssertionError('%s%s' % (label, ('：' + str(detail)) if detail else ''))
    print('OK  %s' % label)


def main():
    # 1. 普卡识别
    check(store.base_card(108662) == 108662, 'Frenkie 普卡 = card_id==person')
    check(store.base_card(7511) == 7511, 'Messi 普卡 = card_id==person')
    check(store.base_card(162114) == 162114, 'Yamal 普卡 = card_id==person')

    # 2. 普卡数据预填
    frenkie = D.from_person(108662, 0x50)
    check(frenkie.name == 'Frenkie de Jong', 'Frenkie 官方名字', frenkie.name)
    check((frenkie.record['height'], frenkie.record['weight'], frenkie.record['age'])
          == (181, 74, 29), 'Frenkie 普卡身体数据', (frenkie.record['height'],
                                                     frenkie.record['weight'],
                                                     frenkie.record['age']))
    check((frenkie.record['foot'], frenkie.record['wf_acc'], frenkie.record['wf_usage'])
          == (0, 2, 2), 'Frenkie 惯用脚/弱足', (frenkie.record['foot'],
                                                frenkie.record['wf_acc'],
                                                frenkie.record['wf_usage']))
    check(frenkie.data_mode == 'base' and frenkie.data_from == 108662,
          'Frenkie 数据来源标记为普卡', (frenkie.data_mode, frenkie.data_from))
    check(frenkie.design_name == '', '设计名默认空（不继承模板）', frenkie.design_name)

    messi = D.from_person(7511, 0x50)
    check((messi.record['height'], messi.record['weight'], messi.record['age'])
          == (170, 67, 39), 'Messi 使用普卡而非 0500 Epic', (messi.record['height'],
                                                             messi.record['weight'],
                                                             messi.record['age']))
    check(messi.data_from == 7511, 'Messi 数据来源卡 = 普卡', messi.data_from)
    check(D.from_person(7511, 0x51).style == 0x51,
          'Style 由调用方显式指定，不从普卡继承')

    # 3. 零基线默认值
    default = D.from_default(0x50, name='TEST PLAYER')
    check(default.record['strength_a'] == 8 and default.record['strength_b'] == 12,
          '默认数据档 strength_a/b = 8/12',
          (default.record.get('strength_a'), default.record.get('strength_b')))
    args = D.add_args(default, dry_run=True,
                      resolved={'agent': 4000, 'person': 45001, 'card_id': 0})
    check('strength_a=8' in args and 'strength_b=12' in args,
          'add_args 携带 strength_a=8/strength_b=12')
    default_warnings = D.validate_draft(default).get('warnings') or []
    check(any('卡面来源' in w for w in default_warnings),
          'T3 卡面来源缺失在向导/校验阶段提前提示', default_warnings)
    check(D.card_face_source(default)[0] == 'none',
          '默认档无卡面来源时标记 none', D.card_face_source(default))
    check(D.card_face_source(frenkie)[0] in ('card', 'user-images'),
          'Frenkie 有可解析卡面来源', D.card_face_source(frenkie))

    # 4. 新建 Person 跳过已存在 Person
    taken = {store.make_id(0x50, 4000, 45001)}
    got = store.next_person(0x51, 4001, taken)
    check(got != 45001, 'next_person 跳过已存在 person', got)

    # 5. 枚举
    enum_path = os.path.join(APP, 'data', 'field-enums.json')
    with open(enum_path, encoding='utf-8') as fh:
        enums = json.load(fh)['fields']
    check(enums['foot']['0'] == '右脚' and enums['foot']['1'] == '左脚', 'foot 枚举')
    check(enums['wf_acc']['3'] == '很高', 'wf_acc 枚举')
    check(enums['wf_usage']['0'] == '几乎不用', 'wf_usage 枚举')
    check(enums['apt']['2'] == '熟练', 'apt 枚举')
    check('style_in' in enums and 'style_out' in enums, '风格枚举存在')

    # 6. validate_draft 纯校验：不改身份
    probe = D.Draft(name='PROBE', short='PROBE', style=0x50, agent=4000,
                    agent_mode='manual', person_mode='reuse',
                    search={'hit': True, 'person': 7511, 'query': 'MESSI'})
    probe.record = dict(default.record)
    probe.apt = dict(default.apt)
    probe.abilities = dict(default.abilities)
    probe.appearance = dict(default.appearance)
    before = (probe.agent, probe.person_mode, probe.person_final)
    result = D.validate_draft(probe)
    after = (probe.agent, probe.person_mode, probe.person_final)
    check(before == after, 'validate_draft 不修改身份', (before, after))
    check('resolved' in result, 'validate_draft 返回纯预览身份')

    # 7. 特殊卡来源只改数据
    before_app = frenkie.appearance_from
    D.set_data_source(frenkie, 89059368115543)
    check(frenkie.data_mode == 'special' and frenkie.data_from == 89059368115543,
          '特殊卡来源标记', (frenkie.data_mode, frenkie.data_from))
    check(frenkie.appearance_from == before_app, '特殊卡来源不改外观来源',
          (before_app, frenkie.appearance_from))

    print('\nALL BATCH1 CHECKS PASSED')


if __name__ == '__main__':
    main()
