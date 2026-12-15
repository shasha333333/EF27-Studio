# -*- coding: utf-8 -*-
"""批次 2 只读自测：真卡完整编辑 + 107 外观 dry-run + 身份映射。

只使用内存数据和 cpk 的只读解析；**不执行真实 update**。
"""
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

CARD = 105835510494019      # Cheikh Niasse，非组件测试候选


def check(cond, label, detail=''):
    if not cond:
        raise AssertionError('%s%s' % (label, ('：' + str(detail)) if detail else ''))
    print('OK  %s' % label)


def main():
    before = store.sha256(store.live_path())
    d = D.from_card(CARD)
    check(d.mode == 'card' and d.card_id == CARD, '真卡编辑模式/card_id')
    check(len(d.record) == 39 and len(d.apt) == 13 and len(d.abilities) == 26,
          '记录 39 / 适性 13 / 能力 26', (len(d.record), len(d.apt), len(d.abilities)))
    check(len(d.appearance) == 107 and len(d.skills) >= 1 and len(d.com) >= 1,
          '107 外观 + 技能 + Com', (len(d.appearance), len(d.skills), len(d.com)))
    check(D.validate_draft(d).get('errors') == [], '真卡完整数据校验通过',
          D.validate_draft(d).get('errors'))
    try:
        D.add_args(d, dry_run=True)
    except RuntimeError:
        print('OK  真卡禁止走 add --scratch')
    else:
        raise AssertionError('真卡 add_args 没有被拒绝')

    d.record['height'] = 189
    d.appearance['hair_color_r'] = int(d.appearance.get('hair_color_r') or 0) + 1
    edit = D.edit_payload(d, full=True)
    check(set(('fields', 'apt', 'abilities', 'skills', 'com', 'app', 'clear')) <= set(edit),
          'edit_payload 全量覆盖完整数据/外观')
    changed = D.edit_payload(d)
    check(set(changed.get('fields', {})) == {'height'}
          and set(changed.get('app', {})) == {'hair_color_r'}
          and not changed.get('clear'),
          'edit_payload 默认只带变更字段（保护未编辑字段）', changed)
    plan = store.update_card(CARD, edit=edit, dry_run=True)
    check(plan.get('status') == 'dry-run', 'update dry-run 状态', plan.get('status'))
    check(plan.get('record_changed') and plan.get('appearance_changed'),
          'dry-run 同时检测记录与外观变化')
    check(plan.get('player_target') and plan.get('appearance_target'),
          'dry-run 返回 Player.bin / PlayerAppearance.bin 目标哈希')
    check(plan.get('appearance_before', {}).get('hair_color_r') == 10
          and plan.get('appearance_after', {}).get('hair_color_r') == 11,
          '外观字段前后值', (plan.get('appearance_before'), plan.get('appearance_after')))
    check(plan.get('component') is False, '候选卡不是组件')

    # 国家/俱乐部主字段：名称映射 + dry-run（不写盘）
    d.record['nation'] = 236
    d.record['club'] = 108
    edit2 = D.edit_payload(d)
    check(edit2['fields'].get('nation') == 236 and edit2['fields'].get('club') == 108,
          'nation/club 名称映射后写原始 ID')
    check('nation2' not in edit2['fields'] and 'club2' not in edit2['fields']
          and 'youth_id' not in edit2['fields'],
          '实验性身份字段不进入 write edit')

    import json
    idn = json.load(open(os.path.join(APP, 'data', 'identity-names.json'), encoding='utf-8'))
    check(idn['nations'].get('83') == 'Senegal' and idn['nations'].get('236') == 'Spain',
          '国家名称映射', (idn['nations'].get('83'), idn['nations'].get('236')))
    check(idn['clubs'].get('108') == 'FC Barcelona', '俱乐部名称映射', idn['clubs'].get('108'))

    fake = {'card_id': CARD, 'template_ref': 'scratch',
            'edit': {'fields': {'height': 188}}}
    merged = store._merge_component_edit(fake, edit, d.name, d.short)
    check(set(('fields', 'apt', 'abilities', 'skills', 'com', 'app', 'clear')) <= set(merged),
          '组件 edit 元数据隔离合并（不写组件文件）')
    check(len(merged.get('app', {})) == 107, '组件 edit 含 107 外观')

    after = store.sha256(store.live_path())
    check(before == after, 'dry-run 前后 CPK 哈希完全一致（无写盘）', (before, after))
    print('\nALL BATCH2 READ-ONLY CHECKS PASSED')


if __name__ == '__main__':
    main()
