# -*- coding: utf-8 -*-
r"""ef27 造卡机 —— 命令行（球员工坊自带，原 work\ef27-card-lab\cardlab.py）。

    work\ef27-player-workshop\工坊CLI.cmd template freeze --from <满意的一张卡> [--person-start 45001]
                             # 把这张卡冻结成「自带模板」（三张表记录 + 存档行）
    work\ef27-player-workshop\工坊CLI.cmd add --name "MY CARD" [--set ...]
                             # 自带模板出卡：不找 person、不找模板卡，直接写填（默认 default 模板）
    work\ef27-player-workshop\工坊CLI.cmd template list / show
    work\ef27-player-workshop\工坊CLI.cmd add --scratch --name "MY CARD" --design 0501 --person 100000001
                             # 零基线出卡：三张表全 0 + 已解字段全写 + 存档 payload 按 schema 合成
    work\ef27-player-workshop\工坊CLI.cmd find "DAVID VILLA"                      # 按名字找球员（person）
    work\ef27-player-workshop\工坊CLI.cmd faces --person 7511                    # 头模 + 外观组合（只读）
    work\ef27-player-workshop\工坊CLI.cmd config                                 # 看文档配置（person 号段）
    work\ef27-player-workshop\工坊CLI.cmd person 7444                            # 这个人的全部卡（设计/agent/OVR）
    work\ef27-player-workshop\工坊CLI.cmd add --player "DAVID VILLA" --style 80 [--agent 4001] [--dry-run]
                             # 按球员出卡：模板自动挑该人同设计的卡；人不存在/没这个设计 → 拒绝
    work\ef27-player-workshop\工坊CLI.cmd add --name "MY PLAYER" --template 卡号 [--person 45001] [--dry-run]
                             # 旧路径：手动指定模板（GUI 出卡走这条）
    work\ef27-player-workshop\工坊CLI.cmd adopt 89055610056649 [--template 卡号]  # 把已有自制卡登记成组件
    work\ef27-player-workshop\工坊CLI.cmd list                                    # 组件清单 + 是否在 cpk / 存档
    work\ef27-player-workshop\工坊CLI.cmd remove 89055610056649 [--keep-save]     # 从 cpk + 存档删掉
    work\ef27-player-workshop\工坊CLI.cmd apply [--dry-run]                       # 作者更新后重放全部组件
    work\ef27-player-workshop\工坊CLI.cmd status                                  # live 包 / 副本 / 登记 / 组件
    work\ef27-player-workshop\工坊CLI.cmd verify                                  # 逐组件自检（含外观表对齐）
    work\ef27-player-workshop\工坊CLI.cmd repair-appearance [--dry-run]           # 按 Player.bin 顺序重排外观表
    work\ef27-player-workshop\工坊CLI.cmd backups [--json]                        # 备份清单（cpk + 存档 配对）
    work\ef27-player-workshop\工坊CLI.cmd rollback [--stamp S] [--dry-run]        # 回滚（默认撤销上一次写操作）
    work\ef27-player-workshop\工坊CLI.cmd backup-prune [--keep 2] [--apply]       # 轮转：最老 1 份 + 最新 N 份
    work\ef27-player-workshop\工坊CLI.cmd batch --card ID --attr speed=95 [--dry-run]  # 批量改（cpk 只重打包一次）
    work\ef27-player-workshop\工坊CLI.cmd remove-many ID ID ...                   # 批量删
    work\ef27-player-workshop\工坊CLI.cmd ovr --position CF --attr speed=95       # OVR 预演（±5）
    work\ef27-player-workshop\工坊CLI.cmd --version

    （等价：python -B work\ef27-player-workshop\app\lab\cli.py ...）

名字写进 Player.bin，是 ASCII 定长字段：中文名请用拼音/英文（存档里的中文名游戏不读）。
"""
import argparse
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import store  # 本项目自带（原 cardlab_store，挪进 app/lab）  # noqa: E402
import template as _template  # 自带模板（冻结的基线数据包）  # noqa: E402
import textutil  # 名字 ASCII 化（用户不需要自己转）  # noqa: E402
import config as _config      # 文档配置项（person 号段等）  # noqa: E402
import backups as _backups    # 备份体检 / 保留标记 / 删除（不改轮转与 rollback）  # noqa: E402

VERSION = '0.2'


def _die(msg):
    print('[cardlab] 失败：%s' % msg)
    return 1


def _ok(msg):
    print('[cardlab] %s' % msg)


def _check_name(name):
    if not (name or '').strip():
        raise RuntimeError('名字不能为空')
    name = textutil.ascii_name(name, 'PLAYER')
    if len(name) > 60:
        raise RuntimeError('名字最多 60 个字符')
    if any(ord(ch) < 32 for ch in name):
        raise RuntimeError('名字里不能有控制字符')
    return name


def _parse_attrs(items):
    """`--attr speed=95` × N → {'speed': 95}。"""
    attrs = {}
    for item in items or []:
        if '=' not in item:
            raise RuntimeError('--attr 要写成 名字=值：%r' % item)
        key, value = item.split('=', 1)
        attrs[key.strip()] = int(value)
    return attrs


def _free_agent(style, person, taken):
    """本工坊 agent 号段 2000..2100 里第一个没被占用的号（探测 cpk/存档/组件/登记）。"""
    usage = store.agent_usage()
    for agent in store.free_agents(*store.AGENT_RANGE, usage=usage):
        if store.make_id(style, agent, person) not in taken:
            return agent
    raise RuntimeError('本工坊 agent 号段 %d..%d 已用完（cpk/存档/组件/登记都算占用）'
                       % store.AGENT_RANGE)


def cmd_template(args):
    """自带模板：freeze（把一张卡冻结成基线）/ list / show。"""
    action = args.action
    if action == 'list':
        items = _template.list_templates()
        if args.json:
            print(json.dumps(items, ensure_ascii=False))
            return 0
        if not items:
            print('（还没有自带模板：template freeze --from <你满意的卡号>）')
            return 0
        for meta in items:
            pol = meta.get('policy') or {}
            print('%-10s 冻结自 %-16d 设计 %s  person %s  agent %s  %s'
                  % (meta.get('name'), int(meta.get('source_card') or 0),
                     store.design_label(int(meta.get('style') or 0)),
                     ('固定 %s' % pol.get('person')) if pol.get('person_mode') == 'fixed'
                     else '序列 %s+' % (pol.get('person_start') or _config.person_range()[0]),
                     ('固定 %s' % pol.get('agent')) if pol.get('agent_mode') == 'fixed'
                     else '序列 %s+' % pol.get('agent_start', 4001),
                     meta.get('created', '')))
        return 0
    if action == 'show':
        name = args.name or _template.DEFAULT
        pack = _template.load(name)
        if not pack:
            raise RuntimeError('没有模板 %s（先 template freeze --from <卡号>）' % name)
        meta = pack['meta']
        pol = meta.get('policy') or {}
        if args.json:
            print(json.dumps(pack['meta'], ensure_ascii=False))
            return 0
        print('模板        %s（%s）' % (meta.get('name'), _template.dir_for(name)))
        print('冻结自      卡号 %d（%s · %s）'
              % (int(meta.get('source_card') or 0),
                 store.design_label(int(meta.get('style') or 0)),
                 store.name_for_card(int(meta.get('source_card') or 0)) or '?'))
        print('身份策略    person %s / agent %s / 设计 %s'
              % (('固定 %s' % pol.get('person')) if pol.get('person_mode') == 'fixed'
                 else '序列 %s+' % (pol.get('person_start') or _config.person_range()[0]),
                 ('固定 %s' % pol.get('agent')) if pol.get('agent_mode') == 'fixed'
                 else '序列 %s+' % pol.get('agent_start', 4001),
                 store.design_label(int(pol.get('style') or meta.get('style') or 0))))
        print('数据        记录 %s B / 外观 %s B / VD %s B / 存档 payload %s B%s'
              % (meta['bytes']['record'], meta['bytes']['appearance'],
                 meta['bytes']['vd'], meta['bytes']['payload'],
                 '' if meta.get('has_appearance') else '（外观块是空的 → 出卡是默认外观）'))
        print('出卡        add --name "X" [--set ...]（不给 --player/--person/--template）')
        return 0

    if args.from_card is None:
        raise RuntimeError('freeze 要给 --from <卡号>')
    policy = {}
    if args.person is not None:
        policy.update(person=int(args.person), person_mode='fixed')
    if args.person_start is not None:
        policy.update(person_start=int(args.person_start), person_mode='sequence')
    if args.agent is not None:
        policy.update(agent=int(args.agent), agent_mode='fixed')
    if args.agent_start is not None:
        policy.update(agent_start=int(args.agent_start), agent_mode='sequence')
    if args.style is not None:
        policy.update(style=int(args.style))
    meta = _template.freeze(args.from_card, name=args.name or _template.DEFAULT,
                            policy=policy, force=args.force)
    pol = meta['policy']
    if args.json:
        print(json.dumps(meta, ensure_ascii=False))
        return 0
    print('模板        %s → %s' % (meta['name'], meta['path']))
    print('冻结自      %d（%s · %s）'
          % (meta['source_card'], store.design_label(meta['style']),
             store.name_for_card(meta['source_card']) or '?'))
    print('数据        记录 %d B / 外观 %d B / VD %d B / payload %d B'
          % (meta['bytes']['record'], meta['bytes']['appearance'], meta['bytes']['vd'],
             meta['bytes']['payload']))
    print('身份策略    person %s / agent %s'
          % (('固定 %s' % pol['person']) if pol['person_mode'] == 'fixed'
             else '序列 %s+' % (pol.get('person_start') or _config.person_range()[0]),
             ('固定 %s' % pol['agent']) if pol['agent_mode'] == 'fixed'
             else '序列 %s+' % pol['agent_start']))
    if not meta['has_appearance']:
        print('注意        来源卡在外观表里没有块（出卡外观是默认值）')
    print('以后出卡    add --name "X" [--set ...]（不用再找 person/找卡）')
    return 0


def _pick_person(args, ids, managed):
    """`--player`（名字）/ `--person`（号）→ (person, 名字)；都没给返回 (None, '')。"""
    if args.player:
        people = store.find_people(args.player, ids=ids, managed=managed)
        if not people:
            raise RuntimeError('找不到球员「%s」：游戏里没有他的记录。换头模/身体数据未支持，'
                               '这条路先禁用（先跑 `find <名字>` 查一下）。' % args.player)
        if len(people) > 1:
            more = '以上' if len(people) >= 20 else ''
            lines = '\n'.join('  person %-7d %s（%d 张卡）'
                              % (p['person'], p['name'], len(p['cards'])) for p in people[:10])
            raise RuntimeError('「%s」匹配到 %s %d 个球员，用 --person 指定其中一个：\n%s'
                               % (args.player, more, len(people), lines))
        return people[0]['person'], people[0]['name']
    if args.person is not None:
        person = int(args.person)
        if not 0 <= person <= 0x0FFFFFFF:
            raise RuntimeError('person 超范围（0~268435455）')
        cards = store.person_cards(person, ids=ids, managed=managed)
        if not cards:
            raise RuntimeError('person %d 在游戏里没有任何卡。换头模/身体数据未支持，这条路先禁用。'
                               % person)
        return person, next((card['name'] for card in cards if card['name']), '')
    return None, ''


def _parse_set(items):
    """--set 语法：field.key=value / apt.CF=2 / ability.speed=90 / skill.AMAZON /
    com.trickster / model=6,9,2,9,9,7,10,5,9,10,3"""
    import fields
    edit = {'fields': {}, 'apt': {}, 'abilities': {}, 'skills': [], 'com': [], 'model': None,
            'app': {}}
    for item in items or []:
        if '=' in item:
            key, raw = item.split('=', 1)
            raw = raw.strip()
        else:
            key, raw = item, ''
        key = key.strip()
        if key.startswith('apt.'):
            name = key[4:].upper()
            if name not in fields.APT_BITS:
                raise RuntimeError('未知位置适性：%s' % name)
            edit['apt'][name] = int(raw)
        elif key.startswith('ability.'):
            name = key[8:]
            if name not in store.ATTR_INDEX:
                raise RuntimeError('未知能力：%s' % name)
            edit['abilities'][str(store.ATTR_INDEX[name])] = int(raw)
        elif key.startswith('skill.'):
            name = key[6:].upper()
            if name not in fields.SKILL_BITS:
                raise RuntimeError('未知技能：%s' % name)
            if name in fields.RESERVED_SKILLS:
                raise RuntimeError('%s 是预留技能（游戏里显示 dummy），不能用；换 HEADER/SOMBRERO 等' % name)
            edit['skills'].append(name)
        elif key.startswith('com.'):
            name = key[4:]
            if name not in fields.COM_SKILLS:
                raise RuntimeError('未知 Com Skill：%s（可用：%s）'
                                   % (name, '、'.join(fields.COM_SKILLS)))
            edit['com'].append(name)
        elif key == 'model':
            vals = [int(x) for x in raw.split(',') if x.strip() != '']
            if len(vals) != 11:
                raise RuntimeError('model 要 11 个整数')
            edit['model'] = vals
        elif key.startswith('app.'):
            name = key[4:]
            import appearance as _ap
            if name not in _ap.FIELDS:
                raise RuntimeError('未知外观字段：%s（名字见 appearance-fields.json）' % name)
            edit['app'][name] = int(raw)
        elif key == 'position' and not raw.lstrip('+-').isdigit():
            name = raw.upper()
            if name not in fields.POSITION_CODES:
                raise RuntimeError('未知位置：%s（可用：%s）'
                                   % (raw, '、'.join(fields.POSITION_CODES)))
            edit['fields']['position'] = fields.POSITION_CODES[name]
        elif key in fields.FIELDS:
            edit['fields'][key] = fields.check_write(key, int(raw))
        else:
            raise RuntimeError('未知字段：%s（可用：%s / apt.X / ability.X / skill.X / com.X / model）'
                               % (key, '、'.join(fields.FIELDS)))
    return {k: v for k, v in edit.items() if v not in (None, {}, [])}


def _parse_unset(items, clears):
    """--unset skill.X / com.X；--clear skills / com / both"""
    import fields
    remove = {'skills': [], 'com': []}
    for item in items or []:
        item = item.strip()
        if item.startswith('skill.'):
            name = item[6:].upper()
            if name not in fields.SKILL_BITS:
                raise RuntimeError('未知技能：%s' % name)
            remove['skills'].append(name)
        elif item.startswith('com.'):
            name = item[4:]
            if name not in fields.COM_SKILLS:
                raise RuntimeError('未知 Com Skill：%s' % name)
            remove['com'].append(name)
        else:
            raise RuntimeError('--unset 只支持 skill.X / com.X：%s' % item)
    out = {}
    if remove['skills'] or remove['com']:
        out['remove'] = remove
    flags = set()
    for c in clears or []:
        if c in ('both', 'all'):
            flags |= {'skills', 'com'}
        elif c in ('skills', 'com'):
            flags.add(c)
        else:
            raise RuntimeError('--clear 只支持 skills / com / both：%s' % c)
    if flags:
        out['clear'] = {k: True for k in flags}
    return out


def _pos_code(value):
    """--pos：数字按原码，名字按主位置码表（GK=0…CF=12）。"""
    if value is None:
        return None
    text = str(value).strip()
    if text.lstrip('+-').isdigit():
        return int(text)
    import fields
    name = text.upper()
    if name not in fields.POSITION_CODES:
        raise RuntimeError('未知位置：%s（可用：%s）'
                           % (value, '、'.join(fields.POSITION_CODES)))
    return fields.POSITION_CODES[name]


def _byte_range(text):
    """--appearance-bytes 14..38 → [14, 38]。"""
    if not text:
        return None
    m = re.fullmatch(r'(\d+)\s*(?:\.\.|-|:)\s*(\d+)', str(text).strip())
    if not m:
        raise RuntimeError('--appearance-bytes 要写成 14..38 这种')
    lo, hi = int(m.group(1)), int(m.group(2))
    if not 0 <= lo <= hi <= 63:
        raise RuntimeError('外观块字节范围是 0..63')
    return [lo, hi]


def _design_style(code):
    """--design 0501 → style 0x51。"""
    if code is None:
        return None
    text = str(code)
    if len(text) != 4 or not text.isdigit():
        raise RuntimeError('--design 要写成 0500 / 0501 这种四位设计码')
    return (int(text[:2]) << 4) | int(text[2:4])


def cmd_add(args):
    attrs = store._check_attr_values(_parse_attrs(args.attr))
    edit = _parse_set(getattr(args, 'set', None))
    edit.update(_parse_unset(getattr(args, 'unset', None), getattr(args, 'clear', None)))
    c = store.read_cpk()
    ids = store.player_ids(store._nc().unwrap(c.read(store.PLAYER)))
    managed = set(store.managed_ids())
    taken = store.taken_ids()

    # 零基线：不克隆任何卡，三张表从 0 开始写
    scratch = bool(getattr(args, 'scratch', False))
    style_override = _design_style(getattr(args, 'design', None))
    if style_override is not None and style_override not in (0x50, 0x51, 0x61):
        raise RuntimeError('新建卡的设计只支持 EPIC 0500 / BT 0501 / ST 0601')
    pos = _pos_code(getattr(args, 'pos', None))
    app_bytes = _byte_range(getattr(args, 'appearance_bytes', None))
    # 零基线默认：特殊设计卡标记（真实 Epic/BigTime 卡的 strA 都是 8；普卡 0/2 不显示 VD 设计名）
    if bool(getattr(args, 'scratch', False)):
        defaults = {'strength_a': 8, 'strength_b': 12}      # unk446 已禁写（见 fields.LOCKED_FIELDS）
        if not any(k.startswith('strength_') for k in (edit.get('fields') or {})):
            edit['fields'] = dict(edit.get('fields') or {}, **defaults)
    if pos is None:
        pos = (edit.get('fields') or {}).get('position')
    if pos is not None:
        edit['fields'] = dict(edit.get('fields') or {}, position=int(pos))

    # 没给 --player/--person/--template 时用自带模板：不找 person、不找模板卡，直接写填
    # （显式 --template-name 时即使给了 --person 也走自带模板，person 当覆盖用）
    bundled = None
    if not scratch and args.template is None and not getattr(args, 'player', None) \
            and (args.person is None or getattr(args, 'template_name', None)):
        bundled = _template.load(getattr(args, 'template_name', None) or _template.DEFAULT)
        if bundled is None and getattr(args, 'template_name', None):
            raise RuntimeError('没有模板 %s：先 template freeze --from <卡号>' % args.template_name)

    person, person_name, template = None, '', None
    app_from = save_from = None
    if scratch:
        if style_override is not None:
            style = style_override
        elif args.style is not None:
            style = int(args.style)
        else:
            style = 0x51
        if not 0 <= style <= 0xFF:
            raise RuntimeError('--style 超范围（0~255）')
        if args.person is not None:
            person = int(args.person)
            if not 0 <= person <= 0x0FFFFFFF:
                raise RuntimeError('person 超范围（0~268435455）')
        agent = int(args.agent) if args.agent is not None else None
        if agent is not None and not store.AGENT_LO <= agent <= store.AGENT_HI:
            raise RuntimeError('--agent 只能用本工坊号段 %d..%d（不和吹雪/官方混）'
                               % store.AGENT_RANGE)
        if person is None:
            person = store.next_person(style, agent if agent is not None else store.AGENT_LO,
                                       taken)
        if agent is None:
            agent = _free_agent(style, person, taken)
        card_id = store.make_id(style, agent, person)
        if card_id in taken:
            raise RuntimeError('卡号 %d 已被占用（cpk / 存档 / 组件里已有）' % card_id)
        template = 0
        app_from = int(args.appearance_from) if getattr(args, 'appearance_from', None) else None
        if app_from is not None and app_from not in ids:
            raise RuntimeError('--appearance-from 的卡 %d 不在 cpk 里' % app_from)
        if app_bytes and app_from is None:
            raise RuntimeError('--appearance-bytes 要配合 --appearance-from 用')
        save_from = int(args.save_from) if getattr(args, 'save_from', None) else None
    elif bundled:
        pol = bundled['meta'].get('policy') or {}
        style = (int(args.style) if args.style is not None
                 else int(pol.get('style', bundled['meta'].get('style', 0x50))))
        person, agent = _template.alloc(pol, style, taken, person=args.person, agent=args.agent)
        template = int(bundled['meta'].get('source_card') or 0)
        card_id = store.make_id(style, agent, person)
        if card_id in taken:
            raise RuntimeError('模板策略算出的卡号 %d 已被占用' % card_id)
    else:
        person, person_name = _pick_person(args, ids, managed)

        template = int(args.template) if args.template else None
        if template is not None and template not in ids:
            raise RuntimeError('模板卡 %d 不在 cpk 里' % template)

        if args.style is not None:
            style = int(args.style)
        elif template is not None:
            style = store.split_id(template)['style']
        else:
            raise RuntimeError('要指定设计：--style 80（0500）或 81（0501）')
        if not 0 <= style <= 0xFF:
            raise RuntimeError('--style 超范围（0~255）')

        if person is not None and template is None:
            looked = store.person_cards(person, ids=ids, managed=managed)
            if not any(card['in_save'] for card in looked):
                raise RuntimeError('person %d 只有 cpk 记录、存档里没有任何卡，不能克隆；'
                                   '换头模/身体数据未支持。' % person)
            picked = store.resolve_person_template(person, style, ids=ids, managed=managed)
            if picked is None:
                have = sorted({store.design_label(card['style']) for card in looked})
                raise RuntimeError('该球员没有 %s 设计的卡（现有：%s）。跨设计克隆未支持，'
                                   '换个设计，或 --template 手动指定。'
                                   % (store.design_label(style), '、'.join(have) or '无'))
            template = picked['card_id']
        elif person is None:
            template = int(args.template or store.DEFAULT_TEMPLATE)
            if not store.is_workshop(template):
                print('[cardlab] 注意：模板 %d 不是工坊卡（不在本工坊/吹雪号段），'
                      '克隆出来的卡可能缺工坊私有字段' % template)

        if store.split_id(template)['style'] != style:
            print('[cardlab] 注意：模板 %d 的设计 %s 和新卡 %s 不一致，'
                  'VD 槽里的设计名不会跟着改'
                  % (template, store.design_label(store.split_id(template)['style']),
                     store.design_label(style)))

        if args.agent is not None:
            agent = int(args.agent)
            if not store.AGENT_LO <= agent <= store.AGENT_HI:
                raise RuntimeError('--agent 只能用本工坊号段 %d..%d（不和吹雪/官方混）'
                                   % store.AGENT_RANGE)
        elif person is not None:
            agent = _free_agent(style, person, taken)
        else:
            agent = store.split_id(template)['agent']

        if person is None:
            person = store.next_person(style, agent, taken)
        card_id = store.make_id(style, agent, person)
        if card_id in taken:
            raise RuntimeError('卡号 %d 已被占用（cpk / 存档 / 组件里已有）' % card_id)

    lo, hi = _config.person_range()
    if not lo <= person <= hi:
        print('[cardlab] 注意：person %d 不在配置号段 %d..%d（%s 的 person_range）；'
              '自动分配不会越界，显式 --person 才会。' % (person, lo, hi, _config.path()))

    if args.name:
        name = _check_name(args.name)
    elif person_name:
        name = _check_name(person_name)
    else:
        if bundled or scratch:
            raise RuntimeError(('零基线出卡' if scratch else '自带模板出卡')
                               + '要给 --name（ASCII，如 --name "ZHANG SAN"）')
        raise RuntimeError('要么给 --name，要么用 --player / --person 让名字默认取球员名')
    short = textutil.ascii_short(args.short or name, 'PLAYER')

    # 动效 conv 行（可选）：自编 agent 要出 f02，必须给 <设计>_<agent>_f02 / _f02_v 两行。
    # --conv-from <源卡号> 借它同设计的哈希；--conv-hash <hash> 直接指定。
    conv_override = None
    conv_from = getattr(args, 'conv_from', None)
    conv_hash = getattr(args, 'conv_hash', None)
    if conv_from or conv_hash:
        design = store.design_label(style)
        keys = store.conv_agent_keys(design, agent)
        craw = store._nc().unwrap(c.read(store.CONV))
        if conv_hash:
            base = str(conv_hash).strip()
            conv_override = {keys[0]: base, keys[1]: base + '_v'}
        else:
            src = int(conv_from)
            sinfo = store.split_id(src)
            src_keys = store.conv_agent_keys(store.design_label(sinfo['style']), sinfo['agent'])
            vals = [store.conv_find(craw, k) for k in src_keys]
            if not all(vals):
                raise RuntimeError('源卡 %d 在 conv 表里没有 %s / %s' % (src, src_keys[0], src_keys[1]))
            conv_override = {keys[0]: vals[0], keys[1]: vals[1]}
        # 横版边框：设计级 m06 经 conv 一跳（大图边框不吃 m06；f04 是齿轮层）
        m06 = '%s_m06' % design
        if m06 in {after for _, after in store.conv_rows(craw)}:
            conv_override['%s_%d_m06' % (design, agent)] = m06

    summary = {'card_id': card_id, 'person': person, 'style': style, 'agent': agent,
               'name': name, 'short': short, 'template': template,
               'template_ref': ('scratch' if scratch
                                else (bundled['meta']['name'] if bundled else None)),
               'attrs': attrs, 'edit': edit, 'dry_run': bool(args.dry_run)}

    if not args.json:
        if scratch:
            extra = []
            if app_from:
                extra.append('外观借 %d' % app_from + (
                    '（只留 %d..%d）' % (app_bytes[0], app_bytes[1]) if app_bytes else ''))
            if save_from:
                extra.append('存档借 %d' % save_from)
            print('模板        零基线%s' % ('（' + '，'.join(extra) + '）' if extra
                                          else '（三张表从 0 起写；外观用默认档）'))
            if args.design_name:
                print('系列名      %s' % args.design_name)
        elif bundled:
            print('模板        自带 %s（冻结自 %d · %s）'
                  % (bundled['meta']['name'], template, store.name_for_card(template) or '?'))
        if person_name:
            print('球员        %s（person %d）' % (person_name, person))
        print('新卡号      %d  (0x%014X)' % (card_id, card_id))
        print('设计/agent  %s / %d    person %d' % (store.design_label(style), agent, person))
        if not bundled and not scratch:
            print('数据基线    %d（%s · %s）'
                  % (template, store.design_label(store.split_id(template)['style']),
                     store.name_for_card(template) or '?'))
        print('名字        %s / %s' % (name, short))
        if conv_override:
            print('动效 conv   %s' % '、'.join('%s→%s' % (k, v) for k, v in conv_override.items()))
        if attrs:
            print('属性        %d 项（写存档 parameters）' % len(attrs))
        if edit:
            print('自写字段    ' + '、'.join(
                '%s×%d' % (k, len(v) if isinstance(v, (dict, list)) else 1)
                for k, v in edit.items()))

    if args.dry_run:
        if args.json:
            print(json.dumps(summary, ensure_ascii=False))
        else:
            print('DRY RUN —— 没有写任何文件。去掉 --dry-run 才执行。')
        return 0

    doc = {
        'format': store.FMT,
        'id': 'card-%d' % card_id,
        'title': name,
        'card_id': card_id,
        'name': name,
        'short': short,
        'template': template,
        'template_ref': ('scratch' if scratch
                         else (bundled['meta']['name'] if bundled else None)),
        'template_source': (int(bundled['meta'].get('source_card') or 0) if bundled else None),
        'appearance_from': app_from,
        'appearance_bytes': app_bytes,
        'design_name': (args.design_name or None),
        'conv': conv_override,
        'save_from': save_from,
        'style': style,
        'agent': agent,
        'person': person,
        'created': time.strftime('%Y-%m-%dT%H:%M:%S'),
        'version': 1,
        'enabled': True,
        'edit': edit or None,
    }
    path = store.write_component(doc)
    if not args.json:
        print('组件        %s' % os.path.relpath(path, store.ROOT))

    try:
        res = store.apply()
    except Exception:
        # 写盘失败（游戏没退/权限）→ 把刚写的组件也撤掉，别留半成品
        try:
            store.delete_component(card_id)
            print('  组件      已回滚（写盘失败）')
        except OSError:
            pass
        raise
    for line in res.get('changes') or []:
        print('  cpk       ' + line)
    if res.get('status') == 'applied':
        print('  cpk       新哈希 %s' % (res.get('sha256') or '')[:16])
        print('  备份       %s' % os.path.relpath(res['backup'], store.ROOT))
    else:
        print('  cpk       %s' % res.get('status'))

    if args.no_save:
        _ok('只写进了 cpk，没加进球队（--no-save）。')
        if args.json:
            print(json.dumps(summary, ensure_ascii=False))
        return 0

    bak = store._backup_save('seed', op='add')
    if scratch:
        save_row = (store.borrow_save(save_from) if save_from
                    else store.blank_save(card_id, style,
                                          subtype=(getattr(args, 'subtype', None) or None)))
    else:
        save_row = bundled['save'] if bundled else None
    created = store.seed_save(card_id, template, name, attrs=attrs,
                              position=getattr(args, 'pos', None), edit=edit,
                              save=save_row)
    if not created:
        _ok('存档里已有这张卡的定义，跳过种卡。')
    else:
        print('  存档       定义/池成员已写（备份 %s）' % os.path.basename(bak))
    res = store.add_to_team(card_id)
    print('  球队       已加入，实例 serial=%d（备份 %s）'
          % (res['serial'], os.path.basename(res['backup'])))
    if conv_override:
        print('  动效 conv   %s（%d 行）' % ('、'.join(conv_override), len(conv_override)))
    store.reserve_agent(agent, card_id)

    _ok('完成。完全退出游戏后启动，卡在球队列表里；卡面还要另外补一层（见下一行）。')
    if args.json:
        print(json.dumps(summary, ensure_ascii=False))
    elif scratch:
        print('  脸/卡面     python -B work\\ef27-base\\libs\\facemodel.py --card %d'
              % card_id)
        print('             工坊CLI.cmd pack4 --card %d --design %s ...'
              % (card_id, store.design_label(style)))
    else:
        print('  卡面        python -B work\\ef27-base\\libs\\facepack.py --card %d --from %d'
              % (card_id, template))
    return 0


def cmd_adopt(args):
    path = store.import_component(args.card_id, args.template)
    _ok('已登记组件：%s' % os.path.relpath(path, store.ROOT))
    _ok('以后 apply / list / verify 都会带上它。')
    return 0


def cmd_update(args):
    if args.list_attrs:
        for name in sorted(store.ATTR_INDEX):
            print('  %-24s 下标 %d' % (name, store.ATTR_INDEX[name]))
        return 0
    attrs = {}
    for item in args.attr or []:
        if '=' not in item:
            raise RuntimeError('--attr 要写成 名字=值：%r' % item)
        key, value = item.split('=', 1)
        attrs[key.strip()] = int(value)
    edit = _parse_set(getattr(args, 'set', None))
    edit.update(_parse_unset(getattr(args, 'unset', None), getattr(args, 'clear', None)))
    if not (args.name or args.short or attrs or edit):
        raise RuntimeError('什么都没改：至少要给 --name / --short / --attr / --set')

    res = store.update_card(args.card_id, name=args.name, short=args.short,
                            attrs=attrs, edit=(edit or None), dry_run=args.dry_run)
    if getattr(args, 'json', False):
        print(json.dumps(res, ensure_ascii=False, default=str))
        return 0
    print('卡号        %s' % args.card_id)
    if res['status'] == 'up-to-date':
        _ok('没有变化，什么都没写。')
        return 0
    for line in res['changes']:
        print('  改动      ' + line)
    if res['status'] == 'dry-run':
        print('DRY RUN —— 没有写任何文件。')
        print('  哈希      %s -> %s' % ((res.get('previous') or '')[:16], (res.get('target') or '')[:16]))
        return 0
    if res.get('backup'):
        print('  cpk       %s（备份 %s）'
              % ((res.get('sha256') or '')[:16], os.path.basename(res['backup'])))
    else:
        print('  cpk       没改')
    print('  存档      %s（备份 %s）'
          % ('/'.join(res.get('save_tables') or []) or '没写', os.path.basename(res.get('save_backup') or '-')))
    if res.get('pruned'):
        print('  轮转      %s' % _prune_line(res['pruned']))
    _ok('应用完成。生成/修改卡面请另外跑 facepack。')
    return 0


def cmd_list(args):
    if getattr(args, 'json', False):
        print(json.dumps(store.cards_overview(), ensure_ascii=False))
        return 0
    comps = store.load_components()
    if not comps:
        print('（components\\ 里还没有卡）')
        return 0
    managed = store.managed_ids()
    team = store.team_ids()
    try:
        c = store.read_cpk()
        ids = set(store.player_ids(store._nc().unwrap(c.read(store.PLAYER))))
    except (OSError, RuntimeError):
        ids = set()
    print('%-16s %-18s %-16s %-6s %-4s %-4s' % ('卡号', '名字', '模板', 'cpk', '定义', '实例'))
    for comp in comps:
        cid = int(comp['card_id'])
        basis = ('bundled:%s' % comp['template_ref']) if comp.get('template_ref') \
            else str(int(comp.get('template') or 0))
        print('%-16d %-18s %-16s %-6s %-4s %-4s' % (
            cid, comp.get('name', '')[:18], basis,
            '有' if cid in ids else '缺',
            '有' if cid in managed else '缺',
            '有' if cid in team else '缺'))
    return 0


def cmd_templates(args):
    items = store.workshop_templates()
    if args.json:
        print(json.dumps(items, ensure_ascii=False))
        return 0
    for c in items:
        print('%-16d %-24s OVR %-3s %s' % (c['card_id'], c['name'][:24], c['ovr'] or '-', c['type'] or ''))
    print('（%d 张工坊卡）' % len(items))
    return 0


def cmd_find(args):
    people = store.find_people(args.query)
    if not people:
        raise RuntimeError('找不到「%s」：游戏里没有这个球员（换头模/身体数据未支持，先不用这条）。'
                           % args.query)
    if args.json:
        print(json.dumps(people, ensure_ascii=False, default=str))
        return 0
    for item in people:
        designs = '、'.join(store.design_label(style) for style in item['designs'])
        flag = '' if item['cloneable'] else '  （存档里没有卡，不能克隆）'
        print('person %-7d %-24s %2d 张卡  %s%s'
              % (item['person'], item['name'], len(item['cards']), designs, flag))
    print('（%d 个球员；`person <号>` 看卡，`add --person <号> --style <设计>` 出卡）'
          % len(people))
    return 0


def cmd_person(args):
    cards = store.person_cards(args.person)
    if not cards:
        raise RuntimeError('person %d 在游戏里没有任何卡' % args.person)
    extra = None
    if getattr(args, 'faces', False):
        import faces as _faces
        extra = _faces.detail(args.person)
    if args.json:
        if extra is None:
            print(json.dumps(cards, ensure_ascii=False, default=str))
        else:
            print(json.dumps({'person': int(args.person), 'cards': cards,
                              'faces': extra['faces'], 'face_count': extra['face_count'],
                              'appearance': extra['appearance'], 'index': extra['index']},
                             ensure_ascii=False, default=str))
        return 0
    print('%-16s %-6s %-5s %-4s %-4s %s' % ('卡号', '设计', 'agent', 'OVR', '存档', '名字'))
    for card in cards:
        print('%-16d %-6s %-5d %-4s %-4s %s'
              % (card['card_id'], store.design_label(card['style']), card['agent'],
                 card['ovr'] if card['ovr'] is not None else '-',
                 '在' if card['in_save'] else '缺', card['name']))
    if extra is not None:
        print('头模        %d（官方 %d / 工坊 %d / 已打容器 %d）—— faces --person %d 看明细'
              % (len(extra['faces']), extra['face_count']['official'],
                 extra['face_count']['workshop'], extra['face_count']['built'], args.person))
        print('外观        %d 种（64 B 块去重）' % len(extra['appearance']))
    return 0


def cmd_faces(args):
    """只读：某个球员（person）的头模资源 + 外观组合。不写任何文件。"""
    import faces as _faces
    person = args.person
    if person is None:
        if not args.name:
            raise RuntimeError('要指定 --person <号> 或 --name "<球员名>"')
        hits = store.find_people(args.name)
        if not hits:
            raise RuntimeError('找不到「%s」：游戏里没有这个球员' % args.name)
        if len(hits) > 1:
            lines = '\n'.join('  person %-7d %-24s %d 张卡'
                              % (h['person'], h['name'], len(h['cards'])) for h in hits[:12])
            raise RuntimeError('「%s」匹配到 %d 个球员，用 --person 指定：\n%s'
                               % (args.name, len(hits), lines))
        person = hits[0]['person']

    det = _faces.detail(person, refresh=args.refresh)
    variants = det['appearance']
    picked = None
    if args.fields:
        n = int(args.fields)
        if not 1 <= n <= len(variants):
            raise RuntimeError('--fields 要在 1..%d 之间（共 %d 种外观）'
                               % (len(variants), len(variants)))
        picked = variants[n - 1]
        picked['fields'] = _faces.appearance_fields(person, picked['key'])
    if args.json:
        print(json.dumps(det, ensure_ascii=False, default=str))
        return 0

    idx = det['index']
    print('person %d  %s（%d 张卡）' % (person, det['name'] or '?', det['cards']))
    print('索引        %s%s（官方 %s 脸 / 工坊 %s 脸）'
          % ('缓存' if idx['cached'] else '已重建', ' ' + idx['built'] if idx['built'] else '',
             idx['sources'].get('official', {}).get('faces', '?'),
             idx['sources'].get('workshop', {}).get('faces', '?')))
    for err in idx['errors']:
        print('  ! %s' % err)
    faces = det['faces']
    print('头模 %d（官方 %d / 工坊 %d / 已打容器 %d / 带发丝 %d）'
          % (len(faces), det['face_count']['official'], det['face_count']['workshop'],
             det['face_count']['built'], det['face_count']['hair']))
    for f in faces:
        print('  %-4s %-5d  %-8s  %s%s%s'
              % (f['group'], f['agent'], '官方' if f['source'] == 'official' else '工坊',
                 f['name'], '  [发丝]' if f['hair'] else '',
                 '  [已打容器]' if f['built'] else ''))
    variants = det['appearance']
    print('外观 %d 种（PlayerAppearance 64 B 块按 +8..64 去重）' % len(variants))
    for n, v in enumerate(variants, 1):
        print('  #%-2d %s  %2d 张  设计 %-22s 代表 %d%s'
              % (n, v['key'], v['count'], ','.join(v['designs']),
                 v['representative'], '  [默认档]' if v['is_default'] else ''))
    lo, hi = det['person_range']
    print('号段        %d..%d（app\\data\\lab\\config.json 的 person_range）' % (lo, hi))
    if picked is not None:
        print('外观 #%d %s 的 107 个字段：' % (int(args.fields), picked['key']))
        for name in sorted(picked['fields']):
            print('  %-30s %d' % (name, picked['fields'][name]))
    elif faces or variants:
        print('提示        --json 给 GUI；--fields N 看第 N 种外观的 107 个字段')
    return 0


def cmd_config(args):
    """文档配置项：看（默认）/ 生成默认文件（--init）。"""
    if args.init:
        res = _config.write_default(force=args.force)
        print('[cardlab] 配置%s：%s'
              % ('已存在（不改，--force 覆盖）' if res['status'] == 'exists' else '已写入',
                 res['path']))
    doc = _config.describe()
    if args.json:
        print(json.dumps(doc, ensure_ascii=False))
        return 0
    print('配置文件    %s%s'
          % (doc['path'], '' if doc['exists'] else '（不存在 → 用默认值；config --init 生成）'))
    pr = doc['person_range']
    print('person 号段 %d..%d（共 %d 个；自动分配只在这里自增，用完报错）'
          % (pr['start'], pr['end'], pr['count']))
    print('用法        add --scratch / --player 自动取号段内空号；显式 --person 可越界（会给警告）')
    return 0


def cmd_show(args):
    view = store.card_view(args.card_id)
    if args.json:
        print(json.dumps(view, ensure_ascii=False, default=str))
        return 0
    print('卡号        %d  (%s)' % (view['card_id'], view['hex']))
    print('位域        style 0x%02X  agent %d  person %d  设计 %s  %s'
          % (view['style'], view['agent'], view['person'], view['design'],
             '工坊卡' if view['workshop'] else '非工坊卡'))
    print('名字        %s / %s（cpk：%s）'
          % (view['name'], view['short'],
             '有' if view['in_cpk'] else '缺'))
    print('安装        %s（卡面容器 %d/3）'
          % ('已安装' if view['installed'] else '未安装/异常', view['face_files']))
    if view['pool']:
        print('卡池        %s' % view['pool'])
    attrs = view['attrs']
    if attrs:
        print('属性        ' + '  '.join('%s=%s' % (k, v) for k, v in attrs.items()))
    return 0


def _pack_movie_cli(card_id, design, agent, usm):
    """`pack4 --f02-usm`：校验 USM → 出影片 pak → 写 conv 的 _f02/_f02_v 两行。"""
    path = os.path.abspath(os.path.expanduser(str(usm)))
    if not os.path.isfile(path):
        raise RuntimeError('USM 不存在：%s' % path)
    if not path.lower().endswith('.usm'):
        raise RuntimeError('--f02-usm 要 .usm 文件：%s' % path)
    with open(path, 'rb') as fh:
        head = fh.read(8)
    size = os.path.getsize(path)
    if head[:4] != b'CRID':
        raise RuntimeError('不是合法 USM（开头应为 CRID）：%s' % path)
    if size < 1024:
        raise RuntimeError('USM 太小（%d B），拒绝出包：%s' % (size, path))

    movie_dir = os.path.join(store.ROOT, 'work', 'ef27-base', 'movie-pack')
    if movie_dir not in sys.path:
        sys.path.insert(0, movie_dir)
    import movielib as ml

    if store.AGENT_LO <= int(agent) <= store.AGENT_HI:
        raise RuntimeError(
            '本工坊 agent 2000-2100 暂不支持新增自制动效（游戏不加载我们新注入的影片条目）。\n'
            '  可用：pack4 --card ... --design ... --f02-map <已有hash或<设计>_<期次>_f02>\n'
            '  即把卡面动效映射到游戏里已有的官方/工坊影片。')
    else:
        built = ml.build_pak(card_id, path)
        dst = ml.install(built['pak'])
        layer = built['layer']
    k1, k2 = store.conv_agent_keys(design, agent)
    conv = store.conv_apply(add={k1: layer, k2: layer + '_v'}, dry_run=False)
    comp = next((c for c in store.load_components()
                 if int(c.get('card_id', 0)) == int(card_id)), None)
    if comp is not None:
        cur = dict(comp.get('conv') or {})
        cur[k1] = layer
        cur[k2] = layer + '_v'
        comp['conv'] = cur
        store.write_component(comp)
    print('  动效      USM %s（%d B，CRID 校验通过）' % (path, size))
    print('  动效      %s → %s' % (os.path.basename(path), dst))
    print('  动效 conv %s → %s；%s → %s_v' % (k1, layer, k2, layer))
    for line in conv.get('changes') or []:
        print('  conv      ' + line)
    return built


def _pack_movie_map(card_id, design, agent, target):
    """把本工坊卡的 f02 映射到已有影片（hash 或官方层名），不生成任何新 pak。"""
    target = str(target).strip()
    if target.lower().endswith('.usm'):
        target = target[:-4]
    if target.endswith('_v'):
        target = target[:-2]
    if not target:
        raise RuntimeError('--f02-map 需要一个已有影片名，例如 c023f938faa5 或 0601_355_f02')
    k1, k2 = store.conv_agent_keys(design, agent)
    conv = store.conv_apply(add={k1: target, k2: target + '_v'}, dry_run=False)
    comp = next((c for c in store.load_components()
                 if int(c.get('card_id', 0)) == int(card_id)), None)
    if comp is not None:
        cur = dict(comp.get('conv') or {})
        cur[k1] = target
        cur[k2] = target + '_v'
        comp['conv'] = cur
        store.write_component(comp)
    print('  动效      映射到已有影片：%s' % target)
    print('  动效 conv %s → %s；%s → %s_v' % (k1, target, k2, target))
    for line in conv.get('changes') or []:
        print('  conv      ' + line)
    return target


def cmd_pack4(args):
    """官方四槽打包（f01/f09/_l/_），可选把设计层写成自编 agent 的名字。"""
    if store.game_running():
        raise RuntimeError('游戏或网关仍在运行：先完全退出再出包（~mods / cpk 会被占用）')
    import sys as _sys
    here = os.path.dirname(os.path.abspath(__file__))
    app_dir = os.path.dirname(here)
    base = os.path.join(store.ROOT, 'work', 'ef27-base')
    for p in (app_dir, os.path.dirname(app_dir),
              os.path.join(base, 'card-render'), os.path.join(base, 'mod-pack')):
        if p not in _sys.path:
            _sys.path.insert(0, p)
    from core import pack as _pack
    from cardrender import preview as _pv

    code = str(args.design)
    if len(code) != 4 or not code.isdigit():
        raise RuntimeError('--design 要写成 0500 / 0501 这种四位设计码')
    style = (int(code[:2]) << 4) | int(code[2:4])
    card_id = int(args.card)
    agent = (card_id >> 28) & 0xFFF
    if args.agent and int(args.agent) != agent:
        raise RuntimeError('--agent %s 和卡号里的 agent %d 不一致' % (args.agent, agent))

    images, notes = {}, []

    def _fetch(cid, slot):
        try:
            got = _pv.fetch_orig(int(cid)) or {}
        except Exception:
            return None
        return got.get(slot)

    if args.bg_card:
        for slot in ('f01', 'f09'):
            p = _fetch(args.bg_card, slot)
            if not p:
                try:
                    p = _pv.shared_asset(int(args.bg_card), slot)
                except Exception:
                    p = None
            if p:
                images[slot] = p
                notes.append('%s <- %s' % (slot, os.path.basename(str(p))))
    if args.f01:
        images['f01'] = args.f01
        notes.append('f01 <- %s' % os.path.basename(args.f01))
    if args.f09:
        images['f09'] = args.f09
        notes.append('f09 <- %s' % os.path.basename(args.f09))
    if args.portrait_card:
        for slot in ('_l', '_'):
            p = _fetch(args.portrait_card, slot)
            if p:
                images[slot] = p
                notes.append('%s <- %s' % (slot, os.path.basename(str(p))))
    if args.portrait:
        images['_l'] = args.portrait
        notes.append('_l <- %s' % os.path.basename(args.portrait))
    if args.small:
        images['_'] = args.small
        notes.append('_ <- %s' % os.path.basename(args.small))

    extras = {}
    if getattr(args, 'f04_file', None):
        res = '%s_%d_f04' % (code, agent)
        extras[res] = {'image': args.f04_file, 'size': (240, 340)}
        notes.append('extra %s <- %s' % (res, os.path.basename(args.f04_file)))
    elif args.f04 == 'copy':
        src = None
        if args.bg_card:
            try:
                src = _pv.epic_agent_f04(int(args.bg_card))
            except Exception:
                src = None
            if not src:
                try:
                    src = _pv.design_layer(int(args.bg_card), 'f04')
                except Exception:
                    src = None
        if not src:
            raise RuntimeError('找不到可复制的 f04 设计层（--f04 copy 需要 --bg-card）')
        res = '%s_%d_f04' % (code, agent)
        extras[res] = {'image': src, 'size': (240, 340)}
        notes.append('extra %s <- %s' % (res, os.path.basename(str(src))))

    def _size(text, default):
        try:
            w, h = str(text).lower().replace('×', 'x').split('x')
            return (int(w), int(h))
        except (TypeError, ValueError):
            return default

    if getattr(args, 'm06', None):
        res = '%s_%d_m06' % (code, agent)
        extras[res] = {'image': args.m06, 'size': (180, 120)}
        notes.append('extra %s <- %s（180×120）'
                     % (res, os.path.basename(args.m06)))
    elif getattr(args, 'm06_copy', False):
        src = None
        if args.bg_card:
            try:
                src = _pv.design_layer(int(args.bg_card), 'm06')
            except Exception:                 # noqa: BLE001
                src = None
        if not src:
            raise RuntimeError('找不到可复制的设计级 m06（--m06-copy 需要 --bg-card）')
        res = '%s_%d_m06' % (code, agent)
        extras[res] = {'image': src, 'size': (180, 120)}
        notes.append('extra %s <- %s（180×120）'
                     % (res, os.path.basename(str(src))))

    if getattr(args, 'm01', None):
        res = '%s_%d_m01' % (code, agent)
        extras[res] = {'image': args.m01,
                       'size': _size(getattr(args, 'm01_size', ''), (180, 120))}
        notes.append('extra %s <- %s（180×120）' % (res, os.path.basename(args.m01)))

    for spec in getattr(args, 'extra_res', None) or []:
        name, _, value = str(spec).partition('=')
        if not name or not value:
            raise RuntimeError('--extra-res 要写成 名字=文件[@宽x高]：%s' % spec)
        size = None
        if '@' in value:
            value, _, size_txt = value.rpartition('@')
            size = _size(size_txt, None)
        extras[name] = {'image': value, 'size': size}
        notes.append('extra %s <- %s' % (name, os.path.basename(value)))

    has_static = bool(getattr(args, 'bg_card', None) or getattr(args, 'portrait_card', None)
                      or getattr(args, 'portrait', None) or getattr(args, 'f01', None)
                      or getattr(args, 'f09', None) or getattr(args, 'f04_file', None)
                      or getattr(args, 'small', None) or getattr(args, 'm01', None)
                      or getattr(args, 'm06', None) or getattr(args, 'm06_copy', False)
                      or getattr(args, 'f04', 'none') == 'copy'
                      or bool(getattr(args, 'extra_res', None)))

    # 没显式给背景/框时，尽量从设计层补默认件：否则游戏里没有 f01 就是整卡黑，
    # 没有 f04/m06 就是没框。显式参数永远优先；只跑 --f02-usm 时不碰静态卡面。
    if has_static:
      # 先继承现有容器里没被本次显式覆盖的四槽，避免只改 f04/m06 时
      # 把原来的 _l/_ 清空。
      try:
        existing = _pv.fetch_orig(card_id, refetch=True, hide_mods=False) or {}
        for key in ('f01', 'f09', '_l', '_'):
            if key not in images and existing.get(key):
                images[key] = existing[key]
                notes.append('%s <- 现有容器保留' % key)
      except Exception:                 # noqa: BLE001
        pass
      def _design_asset(slot):
        try:
            return _pv.design_layer(card_id, slot)
        except Exception:                 # noqa: BLE001
            return None

      if 'f01' not in images:
        src = _design_asset('f01')
        if not src:
            try:
                src = _pv.shared_asset(card_id, 'f01')
            except Exception:             # noqa: BLE001
                src = None
        if src:
            images['f01'] = src
            notes.append('f01 <- 设计层自动补 %s' % os.path.basename(str(src)))
      have_extra = {name.rsplit('_', 1)[-1] for name in extras}
      if 'f04' not in have_extra:
        src = _design_asset('f04')
        try:
            from PIL import Image

            def _ring_only(path):
                im = Image.open(str(path)).convert('RGBA')
                a = im.getchannel('A')
                w, h = im.size
                px = a.load()
                cx0, cx1, cy0, cy1 = w // 3, w * 2 // 3, h // 3, h * 2 // 3
                return not any(px[x, y] > 200 for y in range(cy0, cy1)
                               for x in range(cx0, cx1))

            if src and not _ring_only(src):
                # 设计级 f04 是“带中心花纹”的（会像黑罩/齿轮叠在人物上）→ 换纯环
                for period in (316, 318, 258):
                    cand = _pv.design_layer(store.make_id(0x50, period, 1), 'f04')
                    if cand and _ring_only(cand):
                        src = cand
                        notes.append('f04 设计层带中心花纹 → 换成纯环 %s'
                                     % os.path.basename(str(cand)))
                        break
        except Exception:                 # noqa: BLE001
            pass
        if src:
            extras['%s_%d_f04' % (code, agent)] = {'image': src, 'size': (240, 340)}
            notes.append('extra %s_%d_f04 <- 设计层自动补 %s'
                         % (code, agent, os.path.basename(str(src))))
      for slot, size in (('m06', (180, 120)), ('m01', (180, 120))):
        if slot in have_extra:
            continue
        src = _design_asset(slot)
        if src:
            extras['%s_%d_%s' % (code, agent, slot)] = {'image': src, 'size': size}
            notes.append('extra %s_%d_%s <- 设计层自动补 %s'
                         % (code, agent, slot, os.path.basename(str(src))))

      # 0600/0601（Highlight/ShowTime）的大图框是设计级的（native-layers 里这些卡没有 f04），
      # agent 级 f04 游戏不读；同一张纯环再写一份 <设计>_0_f04。
      key_f04 = '%s_%d_f04' % (code, agent)
      if code.startswith('06') and key_f04 in extras:
        extras['%s_0_f04' % code] = dict(extras[key_f04])
        notes.append('extra %s_0_f04 <- 设计级大图框（060x 用）' % code)

    usm = getattr(args, 'f02_usm', None)
    movie_map = getattr(args, 'f02_map', None)
    if not images and not extras and not usm and not movie_map:
        raise RuntimeError('没有任何图可打（至少给 --bg-card / --portrait-card / --f04-file / --f02-map / --f02-usm）')
    if usm and movie_map:
        raise RuntimeError('--f02-usm 和 --f02-map 只能二选一')
    print('卡号      %d（%s / agent %d）' % (card_id, code, agent))
    if images or extras:
        out = args.out or _pack.mod_dir()
        files, items = _pack.make_container(card_id, images, out, name=args.name,
                                            design=code, extras=extras)
        for line in notes:
            print('  层        ' + line)
        for f in files:
            print('  写出      %s' % os.path.basename(str(f)))
        print('资源数    %d' % len(items))
    if usm:
        _pack_movie_cli(card_id, code, agent, usm)
    if movie_map:
        _pack_movie_map(card_id, code, agent, movie_map)
    return 0


def _roster_presets(path=None):
    p = path or os.path.join(store.ROOT, 'work', 'ef27-player-workshop',
                             'app', 'data', 'cardface-presets.json')
    try:
        raw = json.loads(open(p, encoding='utf-8').read())
    except (OSError, ValueError):
        return {}
    return {str(x.get('name')): x for x in (raw.get('presets') or [])
            if isinstance(x, dict) and x.get('name')}


def _roster_conv(style, agent, preset, craw):
    """按 preset 的 f02 给新 agent 生成 conv 两行（值指向已有层/hash）。"""
    f02 = (preset or {}).get('f02')
    if not f02:
        return None
    name = os.path.basename(str(f02))
    if name.lower().endswith('.usm'):
        name = name[:-4]
    if name.endswith('_v'):
        name = name[:-2]
    design = store.design_label(style)
    keys = store.conv_agent_keys(design, agent)
    value = store.conv_find(craw, name) or name
    out = {keys[0]: value, keys[1]: value + '_v'}
    m06 = '%s_m06' % design
    if m06 in {after for _, after in store.conv_rows(craw)}:
        out['%s_%d_m06' % (design, agent)] = m06
    return out


def _roster_prefill(person, style):
    """与 GUI `apply_person` 一致：优先普卡；没有普卡用默认档。"""
    import draft as _draft
    import fields as _fields
    base = store.base_card(person)
    data = _draft.read_card_data(base) if base else None
    if data is None:
        base = None
        data = _draft.default_data(style)
    record = {k: int(v) for k, v in (data.get('record') or {}).items()
              if k in _fields.FIELDS and k not in _fields.LOCKED_FIELDS
              }
    edit = {
        'fields': record,
        'apt': {k: int(v) for k, v in (data.get('apt') or {}).items()},
        'abilities': {str(store.ATTR_INDEX[k]): int(v)
                      for k, v in (data.get('abilities') or {}).items()
                      if k in store.ATTR_INDEX},
        'skills': list(data.get('skills') or []),
        'com': list(data.get('com') or []),
        'app': {k: int(v) for k, v in (data.get('appearance') or {}).items()},
        'clear': {'skills': True, 'com': True},
    }
    return base, data, edit


def _find_person_by_name(name):
    """名字 → person：先用 find，再按 ASCII 化后的全名精确匹配。"""
    want = ' '.join(str(name or '').upper().split())
    try:
        people = store.find_people(want)
    except Exception:                 # noqa: BLE001
        people = []
    for p in people:
        if textutil.ascii_name(p.get('name') or '').upper() == want:
            return int(p['person'])
    if people:
        return int(people[0]['person'])
    target = textutil.ascii_name(want)
    found = set()
    for key, label in (store.names_table() or {}).items():
        if textutil.ascii_name(str(label or '')).upper() == target:
            try:
                found.add(int(key) & 0xFFFFFFF)
            except (TypeError, ValueError):
                pass
    return sorted(found)[0] if found else None


def _auto_fetch_images(person, portrait, small, plan_dir):
    """按 person 找现有卡，导出 _l/_ 到 plan 指定路径。返回卡号或 None。"""
    import sys as _sys
    base = os.path.join(store.ROOT, 'work', 'ef27-base', 'card-render')
    if base not in _sys.path:
        _sys.path.insert(0, base)
    from cardrender import preview
    cards = store.person_cards(int(person))
    for card in sorted(cards, key=lambda c: (-int(c.get('ovr') or 0), c['card_id'])):
        try:
            got = preview.fetch_orig(card['card_id'], refetch=True) or {}
        except Exception:             # noqa: BLE001
            continue
        if not (got.get('_l') and got.get('_')):
            continue
        for key, rel in (('_l', portrait), ('_', small)):
            dst = rel if os.path.isabs(rel) else os.path.join(plan_dir, rel)
            os.makedirs(os.path.dirname(dst) or '.', exist_ok=True)
            import shutil
            shutil.copy2(str(got[key]), dst)
        return card['card_id']
    return None


def cmd_roster(args):
    """按 plan JSON 一次造一批卡，再逐卡补卡面容器。"""
    plan_path = os.path.abspath(os.path.expanduser(str(args.plan)))
    try:
        plan = json.loads(open(plan_path, encoding='utf-8').read())
    except (OSError, ValueError) as exc:
        raise RuntimeError('读不了 roster plan：%s' % exc)
    style = _design_style(plan.get('design') or '0601')
    if style not in (0x50, 0x51, 0x61):
        raise RuntimeError('roster 的设计只支持 0500 / 0501 / 0601')
    design_name = plan.get('design_name') or 'FC Barcelona 26-27'
    players = [({'name': x} if isinstance(x, str) else x)
               for x in (plan.get('players') or [])]
    if not players:
        raise RuntimeError('roster plan 里没有 players')
    preset_name = plan.get('preset')
    preset = _roster_presets(plan.get('preset_file')).get(preset_name)
    if preset_name and preset is None:
        raise RuntimeError('找不到组合 %s（检查 app/data/cardface-presets.json）' % preset_name)
    preset = preset or {}
    root = preset.get('root') or plan.get('resource_root') \
        or 'app/data/resources/design_epic_bigtime_showtime_dist'
    root = root if os.path.isabs(root) else os.path.join(store.ROOT, 'work',
                                                         'ef27-player-workshop', root)
    plan_dir = os.path.dirname(plan_path)
    c = store.read_cpk()
    ids = store.player_ids(store._nc().unwrap(c.read(store.PLAYER)))
    taken = set(store.taken_ids())
    craw = store._nc().unwrap(c.read(store.CONV))
    docs, plans = [], []
    missing_people, missing_images = [], []
    seen_person = set()
    used_agents = set()
    common_set = list(plan.get('set') or [])
    for i, p in enumerate(players):
        if not isinstance(p, dict):
            raise RuntimeError('players[%d] 不是对象' % i)
        name = _check_name(p.get('name'))
        person = int(p.get('person') or 0)
        if person <= 0:
            person = _find_person_by_name(name) or 0
            if person <= 0:
                missing_people.append(name)
                print('  缺 person   %s（请手填 person）' % name)
                continue
            p['person'] = person
        if person in seen_person:
            raise RuntimeError('person %d 在 roster 里重复' % person)
        seen_person.add(person)
        short = textutil.ascii_short(p.get('short') or name, 'PLAYER')
        slug = textutil.ascii_name(name, 'PLAYER').lower().replace(' ', '_')
        p.setdefault('portrait', 'images/%s_l.png' % slug)
        p.setdefault('small', 'images/%s_.png' % slug)
        if not args.dry_run and getattr(args, 'fetch_images', True):
            portrait = p['portrait'] if os.path.isabs(p['portrait']) \
                else os.path.join(plan_dir, p['portrait'])
            small = p['small'] if os.path.isabs(p['small']) \
                else os.path.join(plan_dir, p['small'])
            if not (os.path.isfile(portrait) and os.path.isfile(small)):
                cid = _auto_fetch_images(person, p['portrait'], p['small'], plan_dir)
                if cid:
                    print('  取图        %s ← %d' % (name, cid))
                else:
                    missing_images.append(name)
        agent = p.get('agent')
        if agent is not None:
            agent = int(agent)
        else:
            for cand in store.free_agents(*store.AGENT_RANGE, usage=store.agent_usage()):
                if cand in used_agents:
                    continue
                if store.make_id(style, cand, person) not in taken:
                    agent = cand
                    break
            if agent is None:
                raise RuntimeError('agent 号段已用完（roster 需要每卡独立 agent）')
        if not store.AGENT_LO <= agent <= store.AGENT_HI:
            raise RuntimeError('players[%d] 的 agent %d 不在 %d..%d'
                               % (i, agent, store.AGENT_LO, store.AGENT_HI))
        if agent in used_agents:
            raise RuntimeError('players[%d] 的 agent %d 在 roster 里重复'
                               % (i, agent))
        used_agents.add(agent)
        card_id = store.make_id(style, agent, person)
        if card_id in taken:
            raise RuntimeError('卡号 %d 已被占用（players[%d]）' % (card_id, i))
        taken.add(card_id)
        base, base_data, edit = _roster_prefill(person, style)
        over = _parse_set(common_set + list(p.get('set') or []))
        for group in ('fields', 'apt', 'abilities', 'app'):
            if over.get(group):
                edit[group] = dict(edit.get(group) or {}, **over[group])
        if over.get('skills'):
            edit['skills'] = list(dict.fromkeys(
                list(edit.get('skills') or []) + list(over['skills'])))
        if over.get('com'):
            edit['com'] = list(dict.fromkeys(
                list(edit.get('com') or []) + list(over['com'])))
        if over.get('model'):
            edit['model'] = over['model']
        attrs = store._check_attr_values(dict(
            p.get('attrs') if p.get('attrs') else (base_data.get('abilities') or {})))
        pos = _pos_code(p.get('position') or plan.get('position'))
        if pos is None:
            pos = (edit.get('fields') or {}).get('position')
        if pos is not None:
            edit['fields'] = dict(edit.get('fields') or {}, position=int(pos))
        if not any(k.startswith('strength_') for k in (edit.get('fields') or {})):
            edit['fields'] = dict(edit.get('fields') or {},
                                  strength_a=8, strength_b=12)
        conv = _roster_conv(style, agent, preset, craw)
        doc = {
            'format': store.FMT, 'id': 'card-%d' % card_id, 'title': name,
            'card_id': card_id, 'name': name, 'short': short,
            'template': 0, 'template_ref': 'scratch', 'template_source': None,
            'appearance_from': None, 'appearance_bytes': None,
            'design_name': design_name, 'conv': conv, 'save_from': None,
            'style': style, 'agent': agent, 'person': person,
            'created': time.strftime('%Y-%m-%dT%H:%M:%S'), 'version': 1,
            'enabled': True, 'edit': edit or None,
        }
        docs.append(doc)
        plans.append((card_id, person, name, short, agent, attrs, edit, conv, p))
        if not args.json:
            print('  计划        %d  %s（person %d，agent %d）'
                  % (card_id, name, person, agent))
    if not plans:
        raise RuntimeError('没有可写的球员：%s' % ('、'.join(missing_people) or 'players 为空'))
    print('组合        %s（%d 人）' % (design_name, len(plans)))
    if missing_people or missing_images:
        miss = {'people': missing_people, 'images': missing_images}
        miss_path = plan_path + '.missing.json'
        try:
            with open(miss_path, 'w', encoding='utf-8') as fh:
                json.dump(miss, fh, ensure_ascii=False, indent=2)
            print('缺失        %s（已写 %s）'
                  % ('、'.join(missing_people + missing_images), os.path.basename(miss_path)))
        except OSError:
            print('缺失        %s' % '、'.join(missing_people + missing_images))
    if args.dry_run:
        if args.json:
            print(json.dumps([{'card_id': x[0], 'name': x[2], 'person': x[1],
                               'agent': x[4]} for x in plans], ensure_ascii=False))
        else:
            print('DRY RUN —— 没有写任何文件。')
        return 0
    # 1) 一次写全部组件并只重打包一次 cpk
    try:
        for doc in docs:
            store.write_component(doc)
        res = store.apply()
    except Exception:
        for doc in docs:
            try:
                store.delete_component(doc['card_id'])
            except OSError:
                pass
        raise
    for line in res.get('changes') or []:
        print('  cpk         ' + line)
    # 2) 存档/球队逐卡写（每张卡仍需要自己的实例）
    if not args.no_save:
        bak = store._backup_save('seed', op='roster')
        for card_id, person, name, short, agent, attrs, edit, conv, p in plans:
            save_row = store.blank_save(card_id, style, subtype=plan.get('subtype'))
            store.seed_save(card_id, 0, name, attrs=attrs,
                            position=(edit.get('fields') or {}).get('position'),
                            edit=edit, save=save_row)
            store.add_to_team(card_id)
            store.reserve_agent(agent, card_id)
        print('  存档         已写入并加入球队（备份 %s）' % os.path.basename(bak))
    # 3) 逐卡补卡面容器（不重打 cpk）
    for card_id, person, name, short, agent, attrs, edit, conv, p in plans:
        def _asset(key, player_key=None):
            value = p.get(player_key or key) or preset.get(key)
            if not value:
                return None
            path = value if os.path.isabs(str(value)) else os.path.join(plan_dir, str(value))
            if not os.path.isfile(path):
                path = value if os.path.isabs(str(value)) else os.path.join(root, str(value))
            return path if os.path.isfile(path) else None
        f01, f04 = _asset('f01'), _asset('f04')
        m06, m01 = _asset('m06'), _asset('m01')
        portrait, small = _asset('portrait'), _asset('small')
        if not all((f01, f04, m06, m01, portrait, small)):
            print('  卡面         %d 跳过：缺图（%s）' % (
                card_id, '、'.join(k for k, v in (
                    ('f01', f01), ('f04', f04), ('m06', m06), ('m01', m01),
                    ('portrait', portrait), ('small', small)) if not v)))
            continue
        ns = argparse.Namespace(
            card=str(card_id), design=store.design_label(style), agent=agent,
            bg_card=None, portrait_card=None, portrait=portrait, f01=f01, f09=None,
            f04_file=f04, small=small, f04='none', m06=m06, m06_copy=False,
            m01=m01, m01_size='180x120', extra_res=[], f02_usm=None, f02_map=None,
            out=None, name=None)
        try:
            cmd_pack4(ns)
        except Exception as exc:
            print('  卡面         %d 失败：%s' % (card_id, exc))
    if args.json:
        print(json.dumps([{'card_id': x[0], 'name': x[2], 'person': x[1],
                           'agent': x[4], 'conv': x[7]} for x in plans],
                         ensure_ascii=False))
    _ok('roster 完成。重启游戏后检查球队列表与卡面。')
    return 0


def cmd_remove(args):
    card_id = int(args.card_id)
    comps = {int(c['card_id']): c for c in store.load_components()}
    in_cpk = store.cpk_has(card_id)
    if card_id not in comps and not in_cpk:
        raise RuntimeError('cpk 和组件里都没有这张卡：%d' % card_id)

    res = store.remove_many([card_id], keep_save=args.keep_save)
    cpk = res['cpk']
    for line in cpk.get('changes') or []:
        print('  cpk       ' + line)
    if cpk.get('status') == 'applied':
        print('  cpk       新哈希 %s' % (cpk.get('sha256') or '')[:16])
    elif not in_cpk:
        print('  cpk       本来就没有')

    stats = (res.get('save') or {}).get(card_id)
    if stats:
        print('  存档       删除：卡 %s / 职业规划 %s / 阵容 %s / meta %s'
              % (stats.get('cards'), stats.get('careerplan'),
                 stats.get('squads'), stats.get('meta')))
    if res.get('backup_stamp'):
        print('  备份       %s（cpk + 存档同一枚，rollback 可成对还原）'
              % res['backup_stamp'])
    _ok('完成。删除前请确认游戏已完全退出。')
    return 0


def cmd_apply(args):
    res = store.apply(dry_run=args.dry_run)
    st = res.get('status')
    if st == 'empty':
        print('（没有组件，什么也没做）')
        return 0
    if st == 'up-to-date':
        print('[cardlab] 已是最新，不需要重放（%s）' % (res.get('sha256') or '')[:16])
        return 0
    if st == 'dry-run':
        print('[cardlab] DRY RUN：%s -> %s' % ((res['previous'] or '')[:12], (res['target'] or '')[:12]))
        for line in res['changes']:
            print('  - ' + line)
        return 0
    print('[cardlab] 已重放并发布：')
    for line in res.get('changes') or []:
        print('  - ' + line)
    print('  新哈希 %s' % (res.get('sha256') or '')[:16])
    for text, ok in res.get('check') or []:
        print('  %s %s' % ('OK  ' if ok else 'FAIL', text))
    return 0 if all(ok for _, ok in (res.get('check') or [])) else 1


def cmd_status(args):
    st = store.status()
    print('游戏根       %s' % st['root'])
    if st.get('simulation'):
        print('隔离模拟     是（本轮隔离根 %s）' % (st.get('iso_run') or ''))
    else:
        print('隔离模拟     否（live）')
    for label, key in (('存档', 'save'), ('组件', 'components'),
                       ('状态', 'state'), ('备份', 'backups'), ('登记', 'installed')):
        print('%-12s %s' % (label, (st.get('paths') or {}).get(key) or ''))
    print('live 包      %s' % st['live'])
    print('盘上哈希     %s' % (st['on_disk'] or '')[:16])
    print('登记哈希     %s' % (st['recorded'] or '')[:16])
    c = st['copies']
    print('副本         game=%s download=%s release=%s  一致=%s' % (
        (c['game'] or '-')[:12], (c['download'] or '-')[:12], (c['release'] or '-')[:12],
        st['copies_consistent']))
    print('上次重放     %s  %s' % ((st['applied'] or '-')[:16], st['applied_at'] or ''))
    print('游戏在跑     %s' % st['game_running'])
    print('组件         %d 个' % len(st['components']))
    for comp in st['components']:
        print('  %-16d %-18s 模板 %-16d %s' % (
            comp['card_id'], comp['name'][:18], comp['template'],
            '工坊卡' if comp['workshop'] else '官方卡'))
    return 0


def cmd_verify(args):
    rows = store.verify_components()
    if not rows:
        print('（没有组件）')
        return 0
    ok_all = True
    for text, ok in rows:
        ok_all = ok_all and ok
        print('%s %s' % ('OK  ' if ok else 'FAIL', text))
    print('[cardlab] %s' % ('全部通过' if ok_all else '有失败项'))
    return 0 if ok_all else 1


def cmd_repair_appearance(args):
    res = store.repair_appearance(dry_run=args.dry_run)
    if args.json:
        print(json.dumps({k: v for k, v in res.items() if k != 'plain'},
                         ensure_ascii=False, default=str))
        return 0
    print('记录        %d 条' % res['records'])
    print('外观表      %d 块，对齐 %d → %d'
          % (res['before'][0], res['before'][1], res['after'][1]))
    if res['missing'] or res['extra']:
        print('缺块        %d，多余 %d（重排后已按顺序补齐/丢弃）'
              % (res['missing'], res['extra']))
    if res['status'] == 'applied':
        print('  备份      %s' % os.path.basename(res['backup']))
        print('  新哈希    %s' % (res.get('sha256') or '')[:16])
        if res['after'][0] == res['records'] and res['after'][1] == res['records']:
            _ok('外观表已对齐')
        else:
            _ok('仍有偏差：块 %d / 记录 %d / 对齐 %d'
                % (res['after'][0], res['records'], res['after'][1]))
    else:
        print('DRY RUN —— 没有写任何文件。' if args.dry_run else '已经对齐，什么都没写。')
    return 0


# ---------------------------------------------------------------- 备份 / 回滚 / 批量

def _mb(n):
    return '%.1f MB' % (n / 1048576.0)


def cmd_backups(args):
    pairs = store.backup_pairs()
    if args.json:
        print(json.dumps(pairs, ensure_ascii=False, default=str))
        return 0
    if not pairs:
        print('（%s 里没有备份）' % os.path.relpath(store.BACKUP_DIR, store.ROOT))
        return 0
    print('%-17s %-20s %-8s %-4s %-4s %10s  %s'
          % ('时间戳', '时间', '操作', 'cpk', '存档', '占用', '备注'))
    for i, p in enumerate(pairs):
        notes = []
        if i == 0:
            notes.append('最新')
        if i == len(pairs) - 1:
            notes.append('基线')
        if p['approx']:
            notes.append('存档为近似配对')
        pin = _backups.pin_info(p['stamp'])
        if pin:
            notes.append('保留：' + (pin.get('reason') or '长期保留'))
        print('%-17s %-20s %-8s %-4s %-4s %10s  %s'
              % (p['stamp'], p['at'], p['op'] or '-',
                 '有' if p['cpk'] else '-', '有' if p['save'] else '-',
                 _mb(p['size']), ' '.join(notes)))
    total = sum(p['size'] for p in pairs)
    print('（%d 份，合计 %s；回滚默认用最新一份）' % (len(pairs), _mb(total)))
    return 0


def cmd_backup_audit(args):
    """只读体检：配对 / 内容 / 保护状态（--full 会真的解析 cpk 与存档）。"""
    rows = _backups.audit(full=args.full)
    if args.json:
        print(json.dumps(rows, ensure_ascii=False, default=str))
        return 0
    if not rows:
        print('（%s 里没有备份）' % os.path.relpath(store.BACKUP_DIR, store.ROOT))
        return 0
    print('%-17s %-20s %10s %-14s %-6s %s'
          % ('时间戳', '时间', '占用', '状态', '配对', '备注'))
    for row in rows:
        state = '受保护' if row['protected'] else ('可删除' if row['complete'] else '不完整')
        note = (row['pin'] or {}).get('reason') or ''
        if row.get('approx'):
            note += ' 近似配对(save %s)' % row.get('save_stamp')
        if args.full:
            note += (' 核验：' + ('通过' if row.get('verify_ok') else
                                  '失败（%s）' % '；'.join(row.get('errors') or [])[:40]))
            if row.get('warnings'):
                note += '（提示：%s）' % '；'.join(row['warnings'])[:40]
        print('%-17s %-20s %10s %-14s %-6s %s'
              % (row['stamp'], row['at'], _mb(row['size']), state,
                 '是' if row['complete'] else '否', note))
        if args.full and row.get('cpk'):
            cpk = row['cpk']
            print('    cpk      %s  players=%d 外观=%d VD残尾=%d 组件=%s 测试卡=%s'
                  % (cpk['sha256'][:16], cpk['players'], cpk['appearance'],
                     cpk['vd_tail'], cpk['components_found'], cpk['test_cards']))
            if row.get('save'):
                save = row['save']
                print('    save     managed=%d gameplayers=%d 组件=%s'
                      % (save['managed'], save['gameplayers'], save['components_found']))
    return 0


def cmd_backup_pin(args):
    info = _backups.pin(args.stamp, args.reason or '长期保留')
    _ok('%s 已标记保留（%s），删除会被业务层拒绝。' % (args.stamp, info['reason']))
    return 0


def cmd_backup_unpin(args):
    item = _backups.unpin(args.stamp)
    if not item:
        _ok('%s 本来就没有保留标记。' % args.stamp)
    else:
        _ok('%s 已解除保留（仍可用 backup-delete 前先核验）。' % args.stamp)
    return 0


def cmd_backup_delete(args):
    plan = _backups.delete(args.stamp, dry_run=not args.apply)
    if args.json:
        print(json.dumps(plan, ensure_ascii=False, default=str))
        return 0 if plan.get('ok') else 1
    if plan.get('error'):
        raise RuntimeError(plan['error'])
    check = plan.get('verify') or {}
    cpk = check.get('cpk') or {}
    save = check.get('save') or {}
    print('核验       通过（cpk players=%s / 外观=%s；save managed=%s）'
          % (cpk.get('players'), cpk.get('appearance'), save.get('managed')))
    print('文件       %s' % '、'.join(os.path.basename(f) for f in plan['files']))
    print('释放       %s' % _mb(plan['freed']))
    if plan['dry_run']:
        print('DRY RUN —— 没有删除；确认后加 --apply。')
        return 0
    _ok('已删除 %s（%d 个文件，%s）'
        % (args.stamp, len(plan.get('removed') or []), _mb(plan['freed'])))
    return 0


def cmd_rollback(args):
    plan = store.rollback(stamp=args.stamp, dry_run=args.dry_run)
    if args.json:
        print(json.dumps(plan, ensure_ascii=False, default=str))
        return 0 if plan.get('ok', True) or args.dry_run else 1
    print('回滚到     %s（%s %s）' % (plan['stamp'], plan['at'], plan['op'] or ''))
    if plan['approx']:
        print('  注意     这份备份的 cpk/存档是近似配对（老备份没有同一枚时间戳）')
    for line in plan['changes']:
        print('  改动      ' + line)
    if args.dry_run:
        print('DRY RUN —— 没有写任何文件。')
        return 0
    if plan.get('published'):
        print('  发布      新哈希 %s（三份副本已同步）' % (plan['published'].get('new') or '')[:16])
    for text, ok in plan.get('check') or []:
        print('%s %s' % ('OK  ' if ok else 'FAIL', text))
    print('[cardlab] %s' % ('回滚完成' if plan.get('ok') else '回滚后自检有问题'))
    return 0 if plan.get('ok') else 1


def cmd_prune(args):
    res = store.prune_backups(keep_latest=args.keep, dry_run=not args.apply)
    if args.json:
        print(json.dumps({k: v for k, v in res.items() if k != 'files'},
                         ensure_ascii=False, default=str))
        return 0
    if not res['drop']:
        print('不需要轮转（保留 %s，没有多余备份）' % '、'.join(res['keep']))
        return 0
    print('保留      %s' % '、'.join(res['keep']))
    print('删除      %d 份（%s）' % (len(res['drop']), _mb(res['freed'])))
    for name in res['drop']:
        print('  - %s' % name)
    if res['dry_run']:
        print('DRY RUN —— 没删。加 --apply 才真删。')
    else:
        print('[cardlab] 已删除 %d 个文件' % len(res['deleted']))
    return 0


def cmd_batch(args):
    if args.plan:
        with open(args.plan, encoding='utf-8') as fh:
            doc = json.load(fh)
        plan = doc.get('cards', doc)
    else:
        attrs = {}
        for item in args.attr or []:
            if '=' not in item:
                raise RuntimeError('--attr 要写成 名字=值：%r' % item)
            key, value = item.split('=', 1)
            attrs[key.strip()] = int(value)
        ids = [int(x) for x in (args.card or [])]
        if not ids:
            ids = [int(c['card_id']) for c in store.load_components()]
        plan = {cid: {'attrs': dict(attrs)} for cid in ids}
    res = store.update_many(plan, dry_run=args.dry_run)
    if args.json:
        print(json.dumps(res, ensure_ascii=False, default=str))
        return 0
    if res['status'] == 'up-to-date':
        print('[cardlab] 没有变化，什么都没写。')
        return 0
    print('卡         %d 张：%s' % (len(res['cards']), '、'.join(str(c) for c in res['cards'])))
    for line in res['changes']:
        print('  改动      ' + line)
    if res['status'] == 'dry-run':
        print('DRY RUN —— 没有写任何文件。')
        return 0
    if res.get('backup'):
        print('  cpk       %s（备份 %s）' % ((res.get('sha256') or '')[:16],
                                            os.path.basename(res['backup'])))
    print('  存档      %s' % ('/'.join(sorted({t for v in (res.get('save_tables') or {}).values()
                                              for t in v})) or '没写'))
    print('  轮转      %s' % _prune_line(res.get('pruned')))
    _ok('批量修改完成。')
    return 0


def cmd_remove_many(args):
    res = store.remove_many(args.card_id, keep_save=args.keep_save)
    if args.json:
        print(json.dumps(res, ensure_ascii=False, default=str))
        return 0
    for line in res['cpk'].get('changes') or []:
        print('  cpk       ' + line)
    for cid, stats in (res.get('save') or {}).items():
        print('  存档      %s 删除：卡 %s / 职业规划 %s / 阵容 %s / meta %s'
              % (cid, stats.get('cards'), stats.get('careerplan'),
                 stats.get('squads'), stats.get('meta')))
    _ok('已删除 %d 张卡。' % len(res['cards']))
    return 0


def _prune_line(pruned):
    if not pruned:
        return '没做'
    if not pruned.get('drop'):
        return '不需要（保留 %s）' % '、'.join(pruned['keep'])
    return '删了 %d 份（%s）' % (len(pruned['drop']), _mb(pruned['freed']))


def cmd_ovr(args):
    attrs = {}
    for item in args.attr or []:
        key, value = item.split('=', 1)
        attrs[key.strip()] = int(value)
    value = store.predict_ovr(attrs, args.position)
    if args.json:
        print(json.dumps({'ovr': value, 'position': args.position, 'attrs': attrs},
                         ensure_ascii=False))
        return 0
    if value is None:
        print('算不了（位置 %r 不在 ovr_weights.json，或缺属性）' % args.position)
        return 1
    print('预演 OVR   %d（%s，±5 参考；游戏按 parameters 重算才是准）'
          % (value, args.position))
    return 0


def cmd_agents(args):
    usage = store.agent_usage()
    free = store.free_agents(usage=usage)
    if args.json:
        print(json.dumps({'used': {str(k): v for k, v in sorted(usage['cards'].items())},
                          'conv': sorted(usage['conv']), 'ours': usage['ours'],
                          'free': free}, ensure_ascii=False))
        return 0
    lo, hi = store.AGENT_RANGE
    others = {k: v for k, v in usage['cards'].items() if not lo <= k <= hi}
    band = {k: v for k, v in usage['cards'].items() if lo <= k <= hi}
    print('号段 %d..%d 之外（官方/吹雪工坊卡）：已占用 %d 个 agent（%s..%s），共 %d 张卡'
          % (lo, hi, len(others),
             min(others) if others else '-', max(others) if others else '-',
             sum(others.values())))
    print('\n号段 %d..%d（本工坊自编 agent）：已占用 %d 个' % (lo, hi, len(band)))
    for agent in sorted(band):
        marks = []
        if agent in usage['conv']:
            marks.append('conv 有行')
        if agent in usage['ours']:
            marks.append('我们的卡 %d' % usage['ours'][agent])
        print('  %-6d %4d 张   %s' % (agent, band[agent], '、'.join(marks) or ''))
    print('\n空闲 %d 个：%s' % (len(free), free))
    print('规则：任何卡只要装进 cpk 就算占用；本工坊只用 %d..%d，用过的号另记在'
          % (lo, hi) +
          ' app\\data\\lab\\agents.json（删卡也不复用）')
    return 0


def cmd_conv(args):
    craw = store._nc().unwrap(store.read_cpk().read(store.CONV))
    if args.action == 'list':
        rows = store.conv_rows(craw)
        if args.design:
            prefix = str(args.design) + '_'
            rows = [r for r in rows if r[0].startswith(prefix)]
        if args.agent is not None:
            tag = '_%d_' % int(args.agent)
            rows = [r for r in rows if tag in r[0]]
        if args.json:
            print(json.dumps([{'before': b, 'after': a} for b, a in rows], ensure_ascii=False))
            return 0
        for before, after in rows[:args.limit]:
            print('  %-40s %s' % (before, after))
        if len(rows) > args.limit:
            print('  …共 %d 行（--limit 调大，或加 --design/--agent 过滤）' % len(rows))
        return 0
    if args.action == 'set':
        if not args.key or not args.value:
            raise RuntimeError('set 要写：conv set <before> <after>')
        res = store.conv_apply(add={args.key: args.value}, dry_run=args.dry_run)
    else:
        if not args.key:
            raise RuntimeError('del 要写：conv del <before>')
        res = store.conv_apply(remove=[args.key], dry_run=args.dry_run)
    for line in res.get('changes') or []:
        print('  ' + line)
    if res['status'] == 'applied':
        print('  cpk       新哈希 %s' % (res.get('sha256') or '')[:16])
        print('  备份      %s' % os.path.relpath(res['backup'], store.ROOT))
    elif res['status'] == 'dry-run':
        print('DRY RUN —— 没有写任何文件。')
    else:
        print('没有变化。')
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog='cardlab', description='ef27 造卡机（命令行）')
    ap.add_argument('--version', action='version', version='0.2')
    sub = ap.add_subparsers(dest='cmd')

    p = sub.add_parser('add', help='按球员造一张自制卡（写 cpk + 存档）')
    p.add_argument('--name', help='卡名（ASCII）；用 --player/--person 时可省，默认取球员名')
    p.add_argument('--short')
    p.add_argument('--player', help='球员名（如 "DAVID VILLA"）：自动解析 person + 同设计的数据基线')
    p.add_argument('--person', type=int,
                   help='person 号（和 --player 二选一；必须是游戏里已有的球员）')
    p.add_argument('--template', type=int,
                   help='手动指定数据基线卡号（一般不用给；默认挑该 person 同设计的卡）')
    p.add_argument('--template-name',
                   help='自带模板名（默认 default；只在不给 --player/--person/--template 时生效）')
    p.add_argument('--design', help='设计码 0501（等价 --style 81）')
    p.add_argument('--scratch', action='store_true',
                   help='零基线出卡：不克隆任何卡，三张表全 0 + 已解字段全写')
    p.add_argument('--appearance-from', type=int,
                   help='零基线对照：只借这张卡的外观块（64 B），其余仍零基线')
    p.add_argument('--appearance-bytes', metavar='A..B',
                   help='配合 --appearance-from：只保留外观块的第 A..B 字节（其余清零）')
    p.add_argument('--save-from', type=int,
                   help='零基线对照：只借这张卡的存档 payload，其余仍零基线')
    p.add_argument('--design-name',
                   help='VD 槽里的系列名（44 B ASCII），如 "FC Barcelona 08-09"')
    p.add_argument('--conv-from', type=int,
                   help='动效：借这张卡同设计的 conv 哈希，给新 agent 补 _f02 / _f02_v 两行')
    p.add_argument('--conv-hash',
                   help='动效：直接指定哈希（如 c789e82971c2），自动补 _f02 / _f02_v 两行')
    p.add_argument('--subtype', help='零基线存档行的 subtype（如 BigTime；默认 None）')
    p.add_argument('--style', type=int, help='设计段（0~255；0500=80 / 0501=81）')
    p.add_argument('--agent', type=int,
        help='agent 号（本工坊只用 2000..2100）；不给就自动挑空号')
    p.add_argument('--attr', action='append', default=[], metavar='名字=值',
                   help='可重复；出卡时直接写进存档 parameters，如 --attr speed=95')
    p.add_argument('--set', action='append', default=[], metavar='K=V',
                   help='可重复；写已解字段，如 --set height=180 --set age=25 --set form=2 '
                        '--set apt.CF=2 --set ability.speed=90 --set skill.HEADER '
                        '--set com.trickster --set model=6,9,2,9,9,7,10,5,9,10,3')
    p.add_argument('--unset', action='append', default=[], metavar='skill.X|com.X',
                   help='可重复；清掉模板继承来的技能/Com Skill')
    p.add_argument('--clear', action='append', default=[], choices=['skills', 'com', 'both'],
                   help='可重复；清空全部技能（skills）/全部 Com Skill（com）/两者（both）')
    p.add_argument('--pos', help='主位置：数字码（0=GK…12=CF）或名字（GK/CB/…/CF）')
    p.add_argument('--no-save', action='store_true', help='只写 cpk，不进球队')
    p.add_argument('--dry-run', action='store_true')
    p.add_argument('--json', action='store_true', help='末行输出 JSON 摘要（GUI 用）')
    p.set_defaults(func=cmd_add)

    p = sub.add_parser('roster', help='按 roster JSON 批量造卡 + 逐卡补卡面（一次重打 cpk）')
    p.add_argument('--plan', required=True, help='名单 JSON（design / design_name / preset / players）')
    p.add_argument('--dry-run', action='store_true')
    p.add_argument('--no-save', action='store_true', help='只写 cpk，不进球队')
    p.add_argument('--no-fetch-images', dest='fetch_images', action='store_false',
                   help='不自动从现有卡导出 _l/_（默认自动）')
    p.add_argument('--json', action='store_true')
    p.set_defaults(func=cmd_roster)

    p = sub.add_parser('adopt', help='把 cpk 里已有的自制卡登记成组件')
    p.add_argument('card_id')
    p.add_argument('--template', type=int)
    p.set_defaults(func=cmd_adopt)

    p = sub.add_parser('update', help='改一张自制卡：名字 / 属性 / 任意已解字段（写 cpk + 存档）')
    p.add_argument('card_id')
    p.add_argument('--name')
    p.add_argument('--short')
    p.add_argument('--attr', action='append', default=[], metavar='名字=值',
                   help='可重复，如 --attr speed=95 --attr stamina=90')
    p.add_argument('--set', action='append', default=[], metavar='K=V',
                   help='可重复，和 add 同一套语法：字段名=值 / apt.CF=2 / ability.speed=99 / '
                        'skill.HEADER / com.trickster / model=0,15,... / app.hair_color_r=200')
    p.add_argument('--unset', action='append', default=[], metavar='skill.X|com.X')
    p.add_argument('--clear', action='append', default=[], choices=['skills', 'com', 'both'])
    p.add_argument('--list-attrs', action='store_true', help='列出可用属性名与下标')
    p.add_argument('--dry-run', action='store_true')
    p.add_argument('--json', action='store_true', help='机器可读（dry-run/GUI 用）')
    p.set_defaults(func=cmd_update)

    p = sub.add_parser('list', help='组件清单')
    p.add_argument('--json', action='store_true', help='机器可读（GUI 用）')
    p.set_defaults(func=cmd_list)

    p = sub.add_parser('show', help='一张卡的完整只读视图')
    p.add_argument('card_id')
    p.add_argument('--json', action='store_true', help='机器可读（GUI 用）')
    p.set_defaults(func=cmd_show)

    p = sub.add_parser('templates', help='工坊卡候选（选模板用）')
    p.add_argument('--json', action='store_true', help='机器可读（GUI 用）')
    p.set_defaults(func=cmd_templates)

    p = sub.add_parser('template', help='自带模板：冻结一张卡当出卡基线（不找 person/不找卡）')
    p.add_argument('action', choices=['freeze', 'list', 'show'])
    p.add_argument('--name', help='模板名（默认 default）')
    p.add_argument('--from', dest='from_card', type=int, help='freeze：来源卡号')
    p.add_argument('--person', type=int, help='freeze：固定 person（同一球员多版本）')
    p.add_argument('--person-start', type=int,
                   help='freeze：每卡新 person 的起点（默认取配置项 person_range，现为 %d）'
                        % _config.person_range()[0])
    p.add_argument('--agent', type=int, help='freeze：固定 agent')
    p.add_argument('--agent-start', type=int, help='freeze：agent 序列起点')
    p.add_argument('--style', type=int, help='freeze：覆盖设计段（默认跟来源卡）')
    p.add_argument('--force', action='store_true', help='freeze：覆盖同名模板')
    p.add_argument('--json', action='store_true', help='机器可读（GUI 用）')
    p.set_defaults(func=cmd_template)

    p = sub.add_parser('find', help='按名字找球员（person）')
    p.add_argument('query')
    p.add_argument('--json', action='store_true', help='机器可读（GUI 用）')
    p.set_defaults(func=cmd_find)

    p = sub.add_parser('person', help='某个 person 的全部卡（设计/agent/OVR/存档）')
    p.add_argument('person', type=int)
    p.add_argument('--faces', action='store_true', help='同时列出头模 / 外观组合（只读）')
    p.add_argument('--json', action='store_true', help='机器可读（GUI 用）')
    p.set_defaults(func=cmd_person)

    p = sub.add_parser('faces', help='某个球员的头模 + 外观组合（只读，不写任何文件）')
    p.add_argument('--person', type=int, help='person 号（和 --name 二选一）')
    p.add_argument('--name', help='球员名（模糊匹配；命中多个要改用 --person）')
    p.add_argument('--fields', type=int, metavar='N',
                   help='打印第 N 种外观的 107 个字段（从 1 数）')
    p.add_argument('--refresh', action='store_true', help='强制重建脸模索引缓存')
    p.add_argument('--json', action='store_true', help='机器可读（GUI 用）')
    p.set_defaults(func=cmd_faces)

    p = sub.add_parser('config', help='文档配置项（person 号段等）：看 / --init 生成默认文件')
    p.add_argument('--init', action='store_true', help='写一份默认 config.json（已存在不覆盖）')
    p.add_argument('--force', action='store_true', help='配合 --init：覆盖已有文件')
    p.add_argument('--json', action='store_true', help='机器可读（GUI 用）')
    p.set_defaults(func=cmd_config)

    p = sub.add_parser('remove', help='删除一张自制卡')
    p.add_argument('card_id')
    p.add_argument('--keep-save', action='store_true', help='只删 cpk，存档里的卡保留')
    p.set_defaults(func=cmd_remove)

    p = sub.add_parser('apply', help='把组件重放进 live cpk（作者更新后用）')
    p.add_argument('--dry-run', action='store_true')
    p.set_defaults(func=cmd_apply)

    p = sub.add_parser('status', help='live 包/副本/登记/组件状态')
    p.set_defaults(func=cmd_status)

    p = sub.add_parser('verify', help='逐组件自检（含外观表对齐）')
    p.set_defaults(func=cmd_verify)

    p = sub.add_parser('repair-appearance', help='按 Player.bin 顺序重排外观表（修复错位）')
    p.add_argument('--dry-run', action='store_true', help='只看统计，不写盘')
    p.add_argument('--json', action='store_true', help='机器可读（GUI 用）')
    p.set_defaults(func=cmd_repair_appearance)

    p = sub.add_parser('pack4', help='官方四槽打包（f01/f09/_l/_ + f04/m01/m06 + f02 影片/conv）')
    p.add_argument('--card', required=True, help='目标卡号')
    p.add_argument('--design', required=True, help='设计码，如 0500 / 0501')
    p.add_argument('--agent', help='校验用：和卡号里的 agent 对一下')
    p.add_argument('--bg-card', help='取 f01/f09（和 f04 源）的卡号')
    p.add_argument('--portrait-card', help='取 _l / _ 的卡号')
    p.add_argument('--portrait', help='自己的立绘图')
    p.add_argument('--f01', help='自己的 f01 底纹（240×340）')
    p.add_argument('--f09', help='自己的 f09 角标（240×340）')
    p.add_argument('--f04-file', help='自己的 f04 设计层（写成 <设计>_<agent>_f04）')
    p.add_argument('--small', help='自己的小图')
    p.add_argument('--f04', choices=['copy', 'none'], default='none',
                   help='copy = 把设计层写成 <设计>_<agent>_f04（自编 agent 关键一步）')
    p.add_argument('--m06', help='自己的横版卡框（写成 <设计>_<agent>_m06，180×120）')
    p.add_argument('--m06-copy', action='store_true',
                   help='从 --bg-card 的设计级 m06 复制一份 <设计>_<agent>_m06')
    p.add_argument('--m01', help='自己的横版底图 m01（写成 <设计>_<agent>_m01，180×120）')
    p.add_argument('--m01-size', default='180x120',
                   help='m01 的画布尺寸，默认 180x120')
    p.add_argument('--f02-usm', help='主体动效 USM：仅非本工坊 agent；本工坊卡暂不支持，请用 --f02-map')
    p.add_argument('--f02-map', help='把本工坊卡 f02 映射到已有影片：'
                                     'c023f938faa5 或 0601_355_f02（不生成新 pak）')
    p.add_argument('--extra-res', action='append', default=[],
                   help='任意额外资源：名字=文件[@宽x高]，可重复；名字会写成 '
                        'Variation2022/<名字>')
    p.add_argument('--out', help='出包目录（默认 ~mods\\CardFace）')
    p.add_argument('--name', help='容器名（默认 CF<后6位>_P）')
    p.set_defaults(func=cmd_pack4)

    p = sub.add_parser('backups', help='备份清单（cpk + 存档，按写操作配对）')
    p.add_argument('--json', action='store_true', help='机器可读（GUI 用）')
    p.set_defaults(func=cmd_backups)

    p = sub.add_parser('backup-audit', help='备份体检：配对 / 内容 / 保留状态（只读）')
    p.add_argument('--full', action='store_true', help='真的解析 cpk 与存档（慢，但最可信）')
    p.add_argument('--json', action='store_true', help='机器可读（GUI 用）')
    p.set_defaults(func=cmd_backup_audit)

    p = sub.add_parser('backup-pin', help='给一份备份加长期保留标记（删除会被拒绝）')
    p.add_argument('stamp')
    p.add_argument('--reason', help='保留原因（默认："长期保留"）')
    p.set_defaults(func=cmd_backup_pin)

    p = sub.add_parser('backup-unpin', help='解除长期保留标记（不会删除）')
    p.add_argument('stamp')
    p.set_defaults(func=cmd_backup_unpin)

    p = sub.add_parser('backup-delete', help='删除一份备份（默认只看；删除前强制核验）')
    p.add_argument('stamp')
    p.add_argument('--apply', action='store_true', help='真删（默认 dry-run）')
    p.add_argument('--json', action='store_true', help='机器可读')
    p.set_defaults(func=cmd_backup_delete)

    p = sub.add_parser('rollback', help='回滚到某次备份（默认最新一份 = 撤销上一次写操作）')
    p.add_argument('--stamp', help='备份时间戳，见 backups；不给 = 最新一份')
    p.add_argument('--dry-run', action='store_true', help='只看会改什么')
    p.add_argument('--json', action='store_true', help='机器可读（GUI 用）')
    p.set_defaults(func=cmd_rollback)

    p = sub.add_parser('backup-prune', help='备份轮转：留最老 1 份 + 最新 N 份')
    p.add_argument('--keep', type=int, default=2, help='保留最新几份（默认 2）')
    p.add_argument('--apply', action='store_true', help='真删（默认只列出）')
    p.add_argument('--json', action='store_true', help='机器可读（GUI 用）')
    p.set_defaults(func=cmd_prune)

    p = sub.add_parser('batch', help='一次改多张卡（cpk 只重打包一次）')
    p.add_argument('--plan', help='JSON 清单：{卡号: {name/short/attrs}}')
    p.add_argument('--card', action='append', default=[], metavar='卡号',
                   help='可重复；不给 = components 里全部')
    p.add_argument('--attr', action='append', default=[], metavar='名字=值',
                   help='可重复，应用到 --card 指定的每张卡')
    p.add_argument('--dry-run', action='store_true')
    p.add_argument('--json', action='store_true', help='机器可读（GUI 用）')
    p.set_defaults(func=cmd_batch)

    p = sub.add_parser('remove-many', help='一次删多张卡（cpk 只重打包一次）')
    p.add_argument('card_id', nargs='+')
    p.add_argument('--keep-save', action='store_true', help='只删 cpk，存档里的卡保留')
    p.add_argument('--json', action='store_true', help='机器可读（GUI 用）')
    p.set_defaults(func=cmd_remove_many)

    p = sub.add_parser('ovr', help='按 ovr_weights.json 预演 OVR（±5 参考）')
    p.add_argument('--position', default='CF')
    p.add_argument('--attr', action='append', default=[], metavar='名字=值')
    p.add_argument('--json', action='store_true')
    p.set_defaults(func=cmd_ovr)

    p = sub.add_parser('agents', help='agent 号占用 / 空闲（本工坊 2000..2100）')
    p.add_argument('--json', action='store_true')
    p.set_defaults(func=cmd_agents)

    p = sub.add_parser('conv', help='动效换算表 filenameConvTable.csv：看/改/删一行')
    p.add_argument('action', choices=['list', 'set', 'del'])
    p.add_argument('key', nargs='?', help='before 键，如 0500_4001_f02')
    p.add_argument('value', nargs='?', help='after 值，如 c789e82971c2')
    p.add_argument('--design', help='list 过滤：设计码，如 0500')
    p.add_argument('--agent', type=int, help='list 过滤：agent 号')
    p.add_argument('--limit', type=int, default=40)
    p.add_argument('--dry-run', action='store_true')
    p.add_argument('--json', action='store_true')
    p.set_defaults(func=cmd_conv)

    args = ap.parse_args(argv)
    if not getattr(args, 'func', None):
        ap.print_help()
        return 0
    try:
        return args.func(args)
    except Exception as exc:  # noqa: BLE001
        return _die(str(exc))


if __name__ == '__main__':
    sys.exit(main())
