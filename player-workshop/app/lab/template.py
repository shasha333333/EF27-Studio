# -*- coding: utf-8 -*-
r"""自带模板：把一张卡冻结成「出卡基线」，之后出卡直接写填，不用再找 person / 找模板卡。

模板包目录 `app\data\templates\<名>\`：

    template.json    元信息 + 出卡策略（person / agent 怎么取、设计段、来源卡号）
    record.bin       400 B   Player.bin 记录（卡号、五个名字段出卡时重写）
    appearance.bin   64 B    外观块（+0/+4 头出卡时重写）
    vd.bin           168 B   PlayerVariationDetail 槽（+0 卡号出卡时重写）
    save.json        managed_cards payload + card_type/subtype + growth_members 行

出卡（`add`）不给 `--player / --person / --template` 时用 default 模板：
不读 cpk 找模板、不读存档找 payload，卡号按策略算（默认每卡新 person、agent 固定），
`--set` 直接写字段。
"""
import hashlib
import json
import os
import re
import time

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), 'data', 'templates')
FMT = 1
NAME_RE = re.compile(r'^[A-Za-z0-9_-]{1,32}$')
DEFAULT = 'default'


def templates_dir():
    return DATA


def dir_for(name):
    name = str(name or DEFAULT)
    if not NAME_RE.fullmatch(name):
        raise RuntimeError('模板名只能用字母/数字/下划线/短横线（1~32）：%r' % name)
    return os.path.join(DATA, name)


def _read_json(path, default=None):
    try:
        with open(path, 'r', encoding='utf-8') as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return default


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + '.tmp'
    with open(tmp, 'wb') as fh:
        fh.write(data)
    os.replace(tmp, path)


def list_templates():
    out = []
    if not os.path.isdir(DATA):
        return out
    for entry in sorted(os.listdir(DATA)):
        path = os.path.join(DATA, entry, 'template.json')
        if os.path.isfile(path):
            meta = _read_json(path, {}) or {}
            if meta.get('name') and meta.get('format') == FMT:
                out.append(meta)
    return out


def load(name=DEFAULT):
    """读模板包；不存在返回 None。文件大小不对直接报错（别拿坏模板出卡）。"""
    d = dir_for(name)
    meta = _read_json(os.path.join(d, 'template.json'))
    if not meta:
        return None
    if meta.get('format') != FMT:
        raise RuntimeError('模板 %s 的格式版本 %r 不认识（要 %d）' % (name, meta.get('format'), FMT))
    sizes = {'record.bin': 400, 'appearance.bin': 64, 'vd.bin': 168}
    blobs = {}
    for fname, want in sizes.items():
        path = os.path.join(d, fname)
        try:
            with open(path, 'rb') as fh:
                data = fh.read()
        except OSError:
            raise RuntimeError('模板 %s 缺文件 %s（重新 template freeze）' % (name, fname))
        if len(data) != want:
            raise RuntimeError('模板 %s 的 %s 是 %d B，应该是 %d B（重新 template freeze）'
                               % (name, fname, len(data), want))
        blobs[fname] = data
    save = _read_json(os.path.join(d, 'save.json'))
    if not save or 'payload' not in save:
        raise RuntimeError('模板 %s 缺 save.json（重新 template freeze）' % name)
    return {
        'meta': meta,
        'record': blobs['record.bin'],
        'appearance': blobs['appearance.bin'],
        'vd': blobs['vd.bin'],
        'save': save,
    }


def alloc(policy, style, taken, person=None, agent=None):
    """按策略算 (person, agent)，保证卡号不在 taken 里。person/agent 显式给了就按固定处理。"""
    import store

    style = int(style)
    if not 0 <= style <= 0xFF:
        raise RuntimeError('--style 超范围（0~255）')
    person_mode = 'fixed' if person is not None else str(policy.get('person_mode') or 'sequence')
    agent_mode = 'fixed' if agent is not None else str(policy.get('agent_mode') or 'fixed')

    if person_mode == 'fixed':
        if person is None:
            person = policy.get('person')
        if person is None:
            raise RuntimeError('模板策略是固定 person，但没配 person 号（template freeze --person <号>）')
        person = int(person)
        if not 0 <= person <= 0x0FFFFFFF:
            raise RuntimeError('person 超范围（0~268435455）')

    if agent_mode == 'fixed':
        if agent is None:
            agent = policy.get('agent')
        if agent is None:
            raise RuntimeError('模板策略是固定 agent，但没配 agent 号')
        agent = int(agent)
        if not store.AGENT_LO <= agent <= store.AGENT_HI:
            raise RuntimeError('agent 只能用本工坊号段 %d..%d（不和吹雪/官方混）'
                               % store.AGENT_RANGE)

    if person is None:
        # 每卡新 person：从配置号段起点往后找第一个空号（agent 固定时直接算）。
        # 2026-12-13：号段来自文档配置项 person_range（默认 45001..45100），不自动越界。
        import config as _config
        start, end = _config.person_range()
        p = int(policy.get('person_start') or start)
        p_end = int(policy.get('person_end') or end)
        while p <= p_end:
            a = int(agent if agent is not None else (policy.get('agent') or store.AGENT_LO))
            if store.AGENT_LO <= a <= store.AGENT_HI and store.make_id(style, a, p) not in taken:
                return p, a
            p += 1
        raise RuntimeError('person 号段 %d..%d 用完了（配置项 person_range，见 %s）'
                           % (start, p_end, _config.path()))

    if agent is None:
        a = int(policy.get('agent_start') or store.AGENT_LO)
        while a <= store.AGENT_HI:
            if store.make_id(style, a, person) not in taken:
                return person, a
            a += 1
        raise RuntimeError('本工坊 agent 号段 %d..%d 用完了（person %d）'
                           % (store.AGENT_LO, store.AGENT_HI, person))

    card_id = store.make_id(style, agent, person)
    if card_id in taken:
        raise RuntimeError('模板策略算出的卡号 %d 已被占用；把 person/agent 策略改成 sequence，'
                           '或显式给 --person/--agent' % card_id)
    return person, agent


def freeze(card_id, name=DEFAULT, policy=None, force=False):
    """把自己满意的一张卡冻结成模板包：三张表的记录 + 存档三行。"""
    import store

    card_id = int(card_id)
    d = dir_for(name)
    if os.path.isdir(d) and not force:
        raise RuntimeError('模板 %s 已存在（覆盖加 --force）' % name)

    c = store.read_cpk()
    praw = store._nc().unwrap(c.read(store.PLAYER))
    vraw = store._nc().unwrap(c.read(store.VD))
    araw = store._nc().unwrap(c.read(store.APPEARANCE))

    ids = store.player_ids(praw)
    if card_id not in ids:
        raise RuntimeError('卡号 %d 不在 Player.bin 里（没法当模板来源）' % card_id)
    i = ids.index(card_id)
    record = praw[i * store.PLAYER_REC:(i + 1) * store.PLAYER_REC]

    vids = store.vd_ids(vraw)
    if card_id not in vids:
        raise RuntimeError('卡号 %d 没有 PlayerVariationDetail 槽（先 apply 或 repair）' % card_id)
    j = vids.index(card_id)
    vd = vraw[j * store.VD_SLOT:(j + 1) * store.VD_SLOT]

    block = store._app_source_block(araw, card_id, ids=ids)
    has_app = block != bytes(store.APP_REC)

    con = store._connect(readonly=True)
    try:
        row = con.execute('select payload, card_type, subtype from managed_cards where card_id=?',
                          (str(card_id),)).fetchone()
        if not row:
            raise RuntimeError('卡号 %d 不在存档 managed_cards 里（模板要能克隆存档行）' % card_id)
        member = con.execute('select pool, payload from growth_members where card=?',
                             (str(card_id),)).fetchone()
    finally:
        con.close()

    info = store.split_id(card_id)
    import config as _config
    _start, _end = _config.person_range()
    pol = {
        'style': info['style'],
        'person_mode': 'sequence', 'person': None, 'person_start': _start,
        'person_end': _end,
        'agent_mode': 'fixed', 'agent': info['agent'], 'agent_start': 4001,
    }
    pol.update(policy or {})
    if pol.get('person') is not None:
        pol['person'] = int(pol['person'])
    save = {
        'payload': json.loads(row[0]),
        'card_type': row[1],
        'subtype': row[2],
        'member': ({'pool': member[0], 'payload': json.loads(member[1])} if member else None),
    }

    os.makedirs(d, exist_ok=True)
    _write(os.path.join(d, 'record.bin'), record)
    _write(os.path.join(d, 'appearance.bin'), block)
    _write(os.path.join(d, 'vd.bin'), vd)
    _write(os.path.join(d, 'save.json'),
           json.dumps(save, ensure_ascii=False, separators=(',', ':')).encode('utf-8'))
    meta = {
        'format': FMT,
        'name': name,
        'created': time.strftime('%Y-%m-%dT%H:%M:%S'),
        'source_card': card_id,
        'style': info['style'],
        'agent': info['agent'],
        'person': info['person'],
        'has_appearance': has_app,
        'policy': pol,
        'sha256': {
            'record': _sha(record),
            'appearance': _sha(block),
            'vd': _sha(vd),
        },
        'bytes': {'record': len(record), 'appearance': len(block), 'vd': len(vd),
                  'payload': len(json.dumps(save['payload']))},
    }
    _write(os.path.join(d, 'template.json'),
           json.dumps(meta, ensure_ascii=False, indent=2).encode('utf-8'))
    meta['path'] = d
    return meta
