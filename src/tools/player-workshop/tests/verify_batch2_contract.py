# -*- coding: utf-8 -*-
"""批次 2 契约验收（T-A 纯函数 / T-B 隔离数据 / T-C 回归）。

只允许在隔离现场 `cache\\simulation\\batch2\\` 里跑；不复制 CPK、不清理、不覆盖旧结果。

用法（在 `work\\ef27-player-workshop` 下）：
    python -B tests\\verify_batch2_contract.py --tier a
    python -B tests\\verify_batch2_contract.py --tier b
    python -B tests\\verify_batch2_contract.py --tier c
    python -B tests\\verify_batch2_contract.py --tier all

T-A：不读 CPK、不需要网关；
T-B：只改 `cache\\simulation\\batch2\\root` 的副本；
T-C：跑批次 1 单测 + 两个 GUI smoke（隔离 env，只 dry-run）。
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
APP = os.path.join(PROJ, 'app')
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import sim_env                       # noqa: E402

CARD = 105835510494019               # Cheikh Niasse（真卡，非组件）
FRENKIE = 89035477461110             # 现有工坊组件

result = {'tests': [], 'status': 'running'}


def ok(label, expected, actual, extra=None):
    passed = expected == actual
    row = {'test': label, 'expected': expected, 'actual': actual, 'ok': passed}
    if extra is not None:
        row['extra'] = extra
    result['tests'].append(row)
    if not passed:
        raise AssertionError('%s expected=%r actual=%r' % (label, expected, actual))
    return row


def truth(label, cond, detail=None):
    return ok(label, True, bool(cond), detail)


def flat(doc, prefix='', out=None):
    if out is None:
        out = {}
    if isinstance(doc, dict):
        for key, value in doc.items():
            flat(value, prefix + '.' + str(key), out)
    elif isinstance(doc, list):
        for index, value in enumerate(doc):
            flat(value, prefix + '[%d]' % index, out)
    else:
        out[prefix] = doc
    return out


def diff(a, b):
    fa, fb = flat(a), flat(b)
    return [(key, fa.get(key), fb.get(key)) for key in sorted(set(fa) | set(fb))
            if fa.get(key) != fb.get(key)]


# ---------------------------------------------------------------- T-A

def tier_a():
    store = sim_env.setup()
    import appearance
    import draft as D
    import fields

    # ---- 1. edit_payload 契约
    data = D.default_data(0x50)
    d = D.Draft(record=dict(data['record']), apt=dict(data['apt']),
                abilities=dict(data['abilities']), appearance=dict(data['appearance']),
                skills=['HEADER', 'TRICKSTER'], com=['trickster'])
    d.original = {'record': dict(d.record), 'apt': dict(d.apt),
                  'abilities': dict(d.abilities), 'appearance': dict(d.appearance),
                  'skills': list(d.skills), 'com': list(d.com)}
    ok('changed-only 无变更 = {}', {}, D.edit_payload(d))

    d.record['height'] = 190
    ok('单字段只带变化字段', {'fields': {'height': 190}}, D.edit_payload(d))
    d.record['height'] = d.original['record']['height']

    d.skills = ['HEADER']
    edit = D.edit_payload(d)
    ok('技能减项：完整新列表 + clear',
       {'skills': ['HEADER'], 'clear': {'skills': True}}, edit)
    d.skills = list(d.original['skills'])

    d.com = []
    ok('Com 清空：空列表 + clear', {'com': [], 'clear': {'com': True}},
       D.edit_payload(d))
    d.com = list(d.original['com'])

    full = D.edit_payload(d, full=True)
    ok('full=True 记录 36 项', 36, len(full['fields']))
    ok('full=True 适性 13 项', 13, len(full['apt']))
    ok('full=True 能力 26 项', 26, len(full['abilities']))
    ok('full=True 外观 107 项', 107, len(full['app']))
    ok('full=True 完整 skills', d.skills, full['skills'])
    ok('full=True 完整 com', d.com, full['com'])
    ok('full=True clear 双 true', {'skills': True, 'com': True}, full['clear'])
    truth('full=True 不包含实验字段',
          not ({'nation2', 'club2', 'youth_id'} & set(full['fields'])))

    # ---- 2. update_card 的空 edit 防御 + apply 门禁
    ok('空字典视为无修改', False, store._edit_has_content({}))
    ok('空组骨架视为无修改', False, store._edit_has_content(
        {'fields': {}, 'apt': {}, 'abilities': {}, 'skills': [], 'com': [],
         'app': {}, 'clear': {}}))
    ok('clear-only 视为有修改', True, store._edit_has_content({'clear': {'skills': True}}))
    ok('apply 门禁：clear-only 需要重放', True,
       store._record_edit_needed({'clear': {'skills': True}}))
    ok('apply 门禁：空 edit 不重放', False, store._record_edit_needed({}))

    # ---- 3. 组件 snapshots（39 / 13 / 26 / 107）
    blank = bytes(400)
    state = fields.record_state(blank)
    ok('组件快照记录 39 项', 39, len(state['fields']))
    ok('组件快照适性 13 项', 13, len(state['apt']))
    ok('组件快照能力 26 项', 26, len(state['abilities']))
    truth('组件快照包含 3 个实验字段',
          {'nation2', 'club2', 'youth_id'} <= set(state['fields']))
    state['app'] = appearance.read(appearance.default_block())
    ok('组件快照外观 107 项', 107, len(state['app']))

    comp = {'card_id': 1, 'edit': {'fields': dict(state['fields']),
                                   'apt': dict(state['apt']),
                                   'abilities': dict(state['abilities']),
                                   'app': dict(state['app']),
                                   'skills': ['HEADER'], 'com': ['trickster'],
                                   'clear': {'skills': True, 'com': True}}}
    merged = store._merge_component_edit(comp, state)
    ok('完整快照替换配方（39 项）', 39, len(merged['fields']))
    ok('完整快照保留 107 外观', 107, len(merged['app']))
    ok('完整快照清空旧技能列表', [], merged['skills'])

    # changed-only 局部 diff 不得打残配方
    partial = store._merge_component_edit({'edit': merged},
                                          {'fields': {'height': 180},
                                           'apt': {}, 'abilities': {}, 'app': {}})
    ok('changed-only 局部 diff 不覆盖完整配方', 39, len(partial['fields']))
    ok('changed-only 局部 diff 保留原外观', 107, len(partial['app']))

    # ---- 4. validate_draft 纯校验（stub 掉 cpk/sha）
    old_sha = D.live_sha
    D.live_sha = lambda: 'stub'
    try:
        probe = D.Draft(name='PROBE', short='PROBE', style=0x50, agent=4000,
                        agent_mode='manual', person_mode='new')
        probe.record = dict(data['record'])
        probe.apt = dict(data['apt'])
        probe.abilities = dict(data['abilities'])
        probe.appearance = dict(data['appearance'])
        before = (probe.agent, probe.person_mode, probe.person_final)
        check = D.validate_draft(probe, taken=set(), resolved={
            'agent': 4000, 'person': 45001, 'card_id': 0,
            'person_mode': 'new', 'note': []})
        ok('validate_draft 纯校验无错误', [], check['errors'])
        ok('validate_draft 不修改身份', before,
           (probe.agent, probe.person_mode, probe.person_final))
    finally:
        D.live_sha = old_sha

    # ---- 5. tables 缓存按 path/size/mtime_ns 失效
    fd, tmp = tempfile.mkstemp(prefix='batch2-cache-', suffix='.cpk')
    os.close(fd)
    old_read, old_nc = store.read_cpk, store._nc
    calls = {'n': 0}

    class _FakeCpk(object):
        def read(self, name):
            return b''

    class _FakeNc(object):
        def unwrap(self, blob):
            return blob

    def _fake_read(path=None):
        calls['n'] += 1
        return _FakeCpk()

    store.read_cpk = _fake_read
    store._nc = lambda: _FakeNc()
    try:
        for attr in ('_TABLES', '_TABLES_KEY', '_CPK_PATH'):
            setattr(D, attr, None)
        D._CPK_PATH = tmp
        D.tables()
        D.tables()
        ok('缓存未变化时只读一次', 1, calls['n'])
        st = os.stat(tmp)
        os.utime(tmp, ns=(st.st_atime_ns + 10 ** 9, st.st_mtime_ns + 10 ** 9))
        D.tables()
        ok('cpk mtime 变化后自动重读', 2, calls['n'])
    finally:
        store.read_cpk = old_read
        store._nc = old_nc
        D.refresh()
        try:
            os.remove(tmp)
        except OSError:
            pass

    # ---- 6. 路径边界守卫（子进程 import，失败即抛）
    _path_guard_tests(store)


def _python():
    cand = os.path.join(os.path.dirname(os.path.dirname(PROJ)), 'python', 'python.exe')
    return cand if os.path.isfile(cand) else (sys.executable or 'python')


def _run_child(code, env_extra, cwd=PROJ):
    """子进程跑一段代码；stdout/stderr 写临时文件（不经过管道）。"""
    env = {k: v for k, v in os.environ.items() if not k.startswith('EF27_')}
    env.update(env_extra)
    out = tempfile.NamedTemporaryFile(delete=False, suffix='.out')
    err = tempfile.NamedTemporaryFile(delete=False, suffix='.err')
    out.close()
    err.close()
    try:
        with open(out.name, 'wb') as fout, open(err.name, 'wb') as ferr:
            proc = subprocess.run([_python(), '-B', '-c', code], cwd=cwd, env=env,
                                  stdout=fout, stderr=ferr, timeout=180)
        with open(out.name, 'rb') as fh:
            stdout = fh.read().decode('utf-8', 'replace')
        with open(err.name, 'rb') as fh:
            stderr = fh.read().decode('utf-8', 'replace')
        return proc.returncode, stdout, stderr
    finally:
        for path in (out.name, err.name):
            try:
                os.remove(path)
            except OSError:
                pass


PROBE = ("import sys; sys.path.insert(0, %r); "
         "import store, json; "
         "print(json.dumps({'sim': store.SIMULATION, 'root': store.ROOT, "
         "'run': store.SIM_RUN, 'components': store.COMPONENTS_DIR, "
         "'backups': store.BACKUP_DIR, 'state': store.STATE, 'proj': store.PROJ}))"
         % os.path.join(APP, 'lab'))


def _path_guard_tests(store):
    sim_env_vars = dict(sim_env.ENVIRON)
    root = sim_env.ROOT
    base = sim_env.BASE
    live_root = os.path.dirname(os.path.dirname(PROJ))

    cases = [
        ('非模拟模式拒绝路径覆盖',
         {'EF27_CARD_LAB_SIMULATION': '0', 'EF27_CARD_LAB_COMPONENTS': os.path.join(APP, 'data', 'components')},
         True),
        ('模拟模式拒绝 live root',
         {'EF27_CARD_LAB_SIMULATION': '1', 'EF27_CARD_LAB_ROOT': live_root,
          'EF27_WORKSHOP_PROJ': os.path.join(base, 'project')},
         True),
        ('模拟模式拒绝隔离根外的 COMPONENTS',
         {'EF27_CARD_LAB_SIMULATION': '1', 'EF27_CARD_LAB_ROOT': root,
          'EF27_WORKSHOP_PROJ': os.path.join(base, 'project'),
          'EF27_CARD_LAB_COMPONENTS': os.path.join(APP, 'data', 'components')},
         True),
        ('模拟模式缺少 PROJ/BACKUPS/STATE 覆盖时拒绝',
         {'EF27_CARD_LAB_SIMULATION': '1', 'EF27_CARD_LAB_ROOT': root},
         True),
    ]
    for label, env, should_fail in cases:
        code, out, err = _run_child(PROBE, env)
        failed = code != 0
        ok(label, should_fail, failed,
           {'rc': code, 'stderr_tail': err.strip().splitlines()[-1:] if err else []})

    code, out, err = _run_child(PROBE, sim_env_vars)
    ok('合法隔离环境可导入 store', 0, code, {'stderr': err[-300:]})
    doc = json.loads(out.strip().splitlines()[-1]) if code == 0 else {}
    truth('合法隔离环境所有路径在隔离根内',
          doc and all(sim_env._inside(doc[key], base)
                      for key in ('root', 'components', 'backups', 'state', 'proj')),
          doc)


# ---------------------------------------------------------------- T-B

def _save_rows(store, cid):
    con = store._connect(readonly=True)
    try:
        out = {}
        for name, table, key, col in (
                ('managed', 'managed_cards', 'card_id', 'payload'),
                ('growth', 'growth_members', 'card', 'payload'),
                ('gameplayer', 'gameplayers', 'id', 'json')):
            row = con.execute('select %s from %s where %s=?' % (col, table, key),
                              (str(cid) if name != 'gameplayer' else cid,)).fetchone()
            out[name] = json.loads(row[0]) if row else None
        return out
    finally:
        con.close()


def _raw_record(store, cid):
    c = store.read_cpk()
    praw = store._nc().unwrap(c.read(store.PLAYER))
    ids = store.player_ids(praw)
    i = ids.index(cid)
    return praw[i * store.PLAYER_REC:(i + 1) * store.PLAYER_REC]


def _raw_appearance(store, cid):
    c = store.read_cpk()
    araw = store._nc().unwrap(c.read(store.APPEARANCE))
    praw = store._nc().unwrap(c.read(store.PLAYER))
    ids = store.player_ids(praw)
    i = ids.index(cid)
    return araw[i * store.APP_REC:(i + 1) * store.APP_REC]


def _cpk_ids(store):
    return store.player_ids(store._nc().unwrap(store.read_cpk().read(store.PLAYER)))


def _comp(store, cid):
    path = store.component_path(cid)
    if not os.path.isfile(path):
        return None
    with open(path, encoding='utf-8') as fh:
        return json.load(fh)


def tier_b():
    store = sim_env.setup()
    import appearance
    import draft as D
    import fields

    identity = json.load(open(os.path.join(APP, 'data', 'identity-names.json'),
                              encoding='utf-8'))
    base_doc = {
        'isolation': {k: getattr(store, k, None) for k in
                      ('SIMULATION', 'ROOT', 'SAVE', 'COMPONENTS_DIR', 'BACKUP_DIR', 'STATE')},
        'sim_run': store.SIM_RUN,
    }

    # ---- B1 空变更：不 repack / 不备份 / 不写存档 / 不轮转
    before = {'cpk': sim_env.sha256(store.live_path()),
              'save': sim_env.sha256(store.SAVE),
              'backups': sim_env.backup_snapshot()}
    d = D.from_card(CARD)
    edit = D.edit_payload(d)
    ok('B1 无变更 edit_payload = {}', {}, edit)
    dry = store.update_card(CARD, edit=edit, dry_run=True)
    ok('B1 dry-run 状态 up-to-date', 'up-to-date', dry.get('status'))
    real = store.update_card(CARD, edit=edit, dry_run=False)
    ok('B1 正式调用也 up-to-date', 'up-to-date', real.get('status'))
    after = {'cpk': sim_env.sha256(store.live_path()),
             'save': sim_env.sha256(store.SAVE),
             'backups': sim_env.backup_snapshot()}
    ok('B1 cpk 未变', before['cpk'], after['cpk'])
    ok('B1 存档未变', before['save'], after['save'])
    ok('B1 备份文件数与清单未变', (before['backups']['count'], before['backups']['manifest']),
       (after['backups']['count'], after['backups']['manifest']))

    # ---- B2 单字段：只写 height（记录 + parameters[47]）
    d = D.from_card(CARD)
    old_height = int(d.record['height'])
    new_height = old_height + 1 if old_height < 200 else old_height - 1
    d.record['height'] = new_height
    edit = D.edit_payload(d)
    ok('B2 单字段 edit 只有 height', {'fields': {'height': new_height}}, edit)
    before_data = D.read_card_data(CARD)
    before_save = _save_rows(store, CARD)
    before_raw = _raw_record(store, CARD)
    res = store.update_card(CARD, edit=edit)
    ok('B2 update 状态 applied', 'applied', res.get('status'))
    D.refresh()
    after_data = D.read_card_data(CARD)
    after_save = _save_rows(store, CARD)
    after_raw = _raw_record(store, CARD)
    ok('B2 记录只改 height', [('.height', old_height, new_height)],
       diff(before_data['record'], after_data['record']))
    ok('B2 外观不变', [], diff(before_data['appearance'], after_data['appearance']))
    ok('B2 存档只改 parameters[47]',
       {('.gameplayer.parameters[47]', old_height, new_height),
        ('.growth.parameters[47]', old_height, new_height),
        ('.managed.parameters[47]', old_height, new_height)},
       set(diff(before_save, after_save)))
    ok('B2 原始字节只改 height 字节', [31],
       [i for i in range(len(before_raw)) if before_raw[i] != after_raw[i]])
    ok('B2 ai_playing_styles 未变',
       (before_save['gameplayer'] or {}).get('ai_playing_styles'),
       (after_save['gameplayer'] or {}).get('ai_playing_styles'))

    # ---- B3 同进程缓存：写完不 refresh，下一次 from_card 必须读到新值
    d = D.from_card(CARD)
    old_weight = int(d.record['weight'])
    new_weight = old_weight + 1 if old_weight < 110 else old_weight - 1
    d.record['weight'] = new_weight
    store.update_card(CARD, edit=D.edit_payload(d))          # 不 D.refresh()
    fresh = D.from_card(CARD)
    ok('B3 同进程 from_card 读到新 weight', new_weight, int(fresh.record['weight']))

    # ---- B4 nation / club 写入 + 读回
    d = D.from_card(CARD)
    old_nation = int(d.record['nation'])
    old_club = int(d.record['club'])
    nation = next(int(k) for k in sorted(identity['nations'], key=int)
                  if int(k) != old_nation)
    club = next(int(k) for k in sorted(identity['clubs'], key=int)
                if int(k) != old_club)
    d.record['nation'] = nation
    d.record['club'] = club
    edit = D.edit_payload(d)
    ok('B4 edit 只带 nation/club', {'fields': {'nation': nation, 'club': club}},
       {'fields': {k: v for k, v in edit.get('fields', {}).items()
                   if k in ('nation', 'club')}})
    before_save = _save_rows(store, CARD)
    store.update_card(CARD, edit=edit)
    D.refresh()
    after_data = D.read_card_data(CARD)
    after_save = _save_rows(store, CARD)
    ok('B4 记录 nation/club 命中', (nation, club),
       (after_data['record']['nation'], after_data['record']['club']))
    ok('B4 名称映射可回读', (identity['nations'][str(nation)],
                            identity['clubs'][str(club)]),
       (identity['nations'].get(str(after_data['record']['nation'])),
        identity['clubs'].get(str(after_data['record']['club']))))
    ok('B4 存档只改两个映射',
       {('.gameplayer._nation_id', old_nation, nation),
        ('.gameplayer.initial_base_team_id', old_club, club),
        ('.growth._nation_id', old_nation, nation),
        ('.growth.initial_base_team_id', old_club, club),
        ('.managed._nation_id', old_nation, nation),
        ('.managed.initial_base_team_id', old_club, club)},
       set(diff(before_save, after_save)))

    # ---- B5 clear-only 组件重放（模板克隆 + 只有 clear 的配方）
    taken = store.taken_ids()
    synth = None
    for agent in range(4060, 4096):
        cid = store.make_id(0x60, agent, 45099)
        if cid not in taken:
            synth = cid
            break
    truth('B5 找到空闲合成卡号', synth is not None)
    doc = {'format': store.FMT, 'id': 'card-%d' % synth, 'title': 'SIM CLEAR',
           'card_id': synth, 'name': 'SIM CLEAR', 'short': 'SIMCLEAR',
           'template': CARD, 'template_ref': None, 'style': 0x60,
           'agent': store.split_id(synth)['agent'],
           'person': 45099, 'version': 1, 'enabled': True,
           'edit': {'clear': {'skills': True, 'com': True}}}
    store.write_component(doc)
    try:
        applied = store.apply(dry_run=False)
        ok('B5 apply 插入合成组件', 'applied', applied.get('status'))
        D.refresh()
        synth_state = fields.record_state(_raw_record(store, synth))
        card_state = fields.record_state(_raw_record(store, CARD))
        ok('B5 clear-only 只清技能/Com', (card_state['fields'], []),
           (synth_state['fields'], synth_state['skills']))
        ok('B5 clear-only Com 也清空', [], synth_state['com'])
    finally:
        if synth in _cpk_ids(store):
            store.drop([synth])
        store.delete_component(synth)
        D.refresh()

    # ---- B6 组件完整快照 + drop/apply 重放
    comp_before = _comp(store, FRENKIE)
    truth('B6 Frenkie 组件存在', comp_before is not None)
    d = D.from_card(FRENKIE)
    old_h = int(d.record['height'])
    old_w = int(d.record['weight'])
    new_h = old_h + 1 if old_h < 200 else old_h - 1
    old_hair = int(d.appearance['hair_color_r'])
    new_hair = (old_hair + 1) % 64
    d.record['height'] = new_h
    d.appearance['hair_color_r'] = new_hair
    store.update_card(FRENKIE, edit=D.edit_payload(d))
    D.refresh()
    comp_after = _comp(store, FRENKIE)
    snapshot = comp_after.get('edit') or {}
    ok('B6 组件快照记录 39 项', 39, len(snapshot.get('fields') or {}))
    ok('B6 组件快照适性 13 项', 13, len(snapshot.get('apt') or {}))
    ok('B6 组件快照能力 26 项', 26, len(snapshot.get('abilities') or {}))
    ok('B6 组件快照外观 107 项', 107, len(snapshot.get('app') or {}))
    ok('B6 组件快照记录新 height', new_h, snapshot['fields'].get('height'))
    ok('B6 组件快照保留其他记录字段', old_w, snapshot['fields'].get('weight'))
    ok('B6 组件快照 clear 双 true', {'skills': True, 'com': True},
       snapshot.get('clear'))
    expect_skills = sorted(D.read_card_data(FRENKIE)['skills'])
    ok('B6 组件快照 skills 与卡一致', expect_skills, snapshot.get('skills'))
    truth('B6 组件快照实验字段仍在',
          {'nation2', 'club2', 'youth_id'} <= set(snapshot['fields']))

    store.drop([FRENKIE])
    truth('B6 隔离 cpk 已移除 Frenkie', FRENKIE not in _cpk_ids(store))
    applied = store.apply(dry_run=False)
    ok('B6 apply 重放状态 applied', 'applied', applied.get('status'))
    D.refresh()
    replay = D.read_card_data(FRENKIE)
    ok('B6 重放 height', new_h, replay['record'].get('height'))
    ok('B6 重放 weight', old_w, replay['record'].get('weight'))
    ok('B6 重放 hair_color_r', new_hair, replay['appearance'].get('hair_color_r'))
    ok('B6 重放外观 107 项', 107, len(replay['appearance']))
    ok('B6 重放 skills', expect_skills, sorted(replay['skills']))
    ok('B6 重放记录字段与快照一致',
       {k: v for k, v in snapshot['fields'].items()},
       {k: replay['record'].get(k) for k in snapshot['fields']})
    again = store.apply(dry_run=False)
    ok('B6 重复 apply 幂等', 'up-to-date', again.get('status'))

    # ---- B7 技能减项 / 清空（changed-only / full=True）
    d = D.from_card(CARD)
    names = sorted(d.skills)
    if len(names) < 2:
        extra = [n for n in sorted(fields.SKILL_BITS)
                 if n not in fields.RESERVED_SKILLS and n not in names][:2]
        store.update_card(CARD, edit={'skills': names + extra,
                                      'clear': {'skills': True}})
        D.refresh()
        d = D.from_card(CARD)
        names = sorted(d.skills)
    keep = names[:-1]
    drop_name = names[-1]
    before_save = _save_rows(store, CARD)
    d.skills = list(keep)
    edit = D.edit_payload(d)
    ok('B7 技能减项 edit 形状', {'skills': keep, 'clear': {'skills': True}}, edit)
    store.update_card(CARD, edit=edit)
    D.refresh()
    after = D.read_card_data(CARD)
    after_save = _save_rows(store, CARD)
    ok('B7 记录技能 = 新列表', keep, sorted(after['skills']))
    ok('B7 存档 _skills = 新列表', keep,
       sorted((after_save['managed'] or {}).get('_skills') or []))
    removed_sid = next(i for i, name in enumerate(fields.SKILL_NAMES)
                       if name.lower() == drop_name.lower())
    removed_idx = fields.PARAM_BY_SKILL[removed_sid]
    ok('B7 被删技能 parameter 归零', 0,
       (after_save['managed']['parameters'] or [])[removed_idx])
    skill_slots = set(fields.PARAM_BY_SKILL.values())
    diff_rows = []
    for row in diff(before_save, after_save):
        path = row[0]
        if '._skills' in path:
            continue
        if '.parameters[' in path and int(path.split('[')[1].rstrip(']')) in skill_slots:
            continue
        diff_rows.append(row)
    ok('B7 其他存档字段不变', [], diff_rows)

    # full=True：删掉一个技能必须真的删掉
    d = D.from_card(CARD)
    pair = sorted(d.skills)
    if len(pair) < 2:
        extra = [n for n in sorted(fields.SKILL_BITS)
                 if n not in fields.RESERVED_SKILLS and n not in pair][:2]
        store.update_card(CARD, edit={'skills': pair + extra,
                                      'clear': {'skills': True}})
        D.refresh()
        d = D.from_card(CARD)
        pair = sorted(d.skills)
    keep = pair[:-1]
    d.skills = list(keep)
    full = D.edit_payload(d, full=True)
    ok('B7 full=True clear 双 true', {'skills': True, 'com': True}, full['clear'])
    store.update_card(CARD, edit=full)
    D.refresh()
    after = D.read_card_data(CARD)
    after_save = _save_rows(store, CARD)
    ok('B7 full=True 删除技能生效', keep, sorted(after['skills']))
    ok('B7 full=True 存档 _skills 同步', keep,
       sorted((after_save['managed'] or {}).get('_skills') or []))

    # ---- B8 Com 减项 / 清空
    d = D.from_card(CARD)
    if not d.com:
        first_com = sorted(fields.COM_SKILLS)[0]
        store.update_card(CARD, edit={'com': [first_com], 'clear': {'com': True}})
        D.refresh()
        d = D.from_card(CARD)
    coms = sorted(d.com)
    if coms:
        keep_com = coms[:-1]
        d.com = list(keep_com)
        edit = D.edit_payload(d)
        ok('B8 Com 减项 edit 形状', {'com': keep_com, 'clear': {'com': True}}, edit)
        store.update_card(CARD, edit=edit)
        D.refresh()
        after = D.read_card_data(CARD)
        ok('B8 记录 Com = 新列表', keep_com, sorted(after['com']))
    # 全部清空
    d = D.from_card(CARD)
    if not d.com:
        first_com = sorted(fields.COM_SKILLS)[0]
        store.update_card(CARD, edit={'com': [first_com], 'clear': {'com': True}})
        D.refresh()
        d = D.from_card(CARD)
    truth('B8 清空前 Com 非空（前置条件）', bool(d.com), sorted(d.com))
    d.com = []
    edit = D.edit_payload(d)
    ok('B8 Com 清空 edit 形状', {'com': [], 'clear': {'com': True}}, edit)
    store.update_card(CARD, edit=edit)
    D.refresh()
    after = D.read_card_data(CARD)
    save_after = _save_rows(store, CARD)
    ok('B8 记录 Com 全空', [], sorted(after['com']))
    ok('B8 存档 ai_playing_styles 全空', [],
       sorted((save_after['managed'] or {}).get('ai_playing_styles') or []))

    # ---- B9 full=True 未编辑字段保护（Frenkie 上只改发色）
    raw_before = _raw_record(store, FRENKIE)
    app_before = _raw_appearance(store, FRENKIE)
    save_before = _save_rows(store, FRENKIE)
    d = D.from_card(FRENKIE)
    hair = int(d.appearance['hair_color_r'])
    new_hair2 = (hair + 1) % 64
    d.appearance['hair_color_r'] = new_hair2
    store.update_card(FRENKIE, edit=D.edit_payload(d, full=True))
    D.refresh()
    raw_after = _raw_record(store, FRENKIE)
    app_after = _raw_appearance(store, FRENKIE)
    save_after = _save_rows(store, FRENKIE)
    ok('B9 full=True 未编辑记录字节不变', raw_before, raw_after)
    ok('B9 full=True 外观只改发色',
       [('.hair_color_r', hair, new_hair2)],
       diff(appearance.read(app_before), appearance.read(app_after)))
    # full=True 会先清 Com 再写 → 允许补一个空的 ai_playing_styles；其余存档内容不变
    ok('B9 full=True 存档只补空 Com 键', [],
       [row for row in diff(save_before, save_after)
        if not row[0].endswith('.ai_playing_styles')])

    # ---- 收尾：组件自检
    check = store.verify_components()
    ok('B10 verify_components 全 OK', [], [text for text, okflag in check if not okflag])

    result['isolation'] = base_doc['isolation']
    result['sim_run'] = base_doc['sim_run']
    result['final'] = {
        'cpk_sha': sim_env.sha256(store.live_path()),
        'save_sha': sim_env.sha256(store.SAVE),
        'backups': sim_env.backup_snapshot()['count'],
        'components': sorted(os.listdir(store.COMPONENTS_DIR)),
    }


# ---------------------------------------------------------------- T-C

def tier_c():
    sim_env.setup()                      # 设隔离 env；子进程会继承
    logs = []
    stamp = time.strftime('%Y%m%d-%H%M%S')
    os.makedirs(sim_env.LOGS, exist_ok=True)
    scripts = [
        ('test_batch1', os.path.join(HERE, 'test_batch1.py')),
        ('gui_smoke_batch1', os.path.join(HERE, 'gui_smoke_batch1.py')),
        ('gui_smoke_batch2', os.path.join(HERE, 'gui_smoke_batch2.py')),
    ]
    for name, script in scripts:
        log_path = os.path.join(sim_env.LOGS, '%s-%s.log' % (name, stamp))
        with open(log_path, 'wb') as fh:
            proc = subprocess.run([_python(), '-B', script], cwd=PROJ,
                                  env=dict(os.environ), stdout=fh, stderr=subprocess.STDOUT,
                                  timeout=900)
        text = open(log_path, encoding='utf-8', errors='replace').read()
        logs.append({'script': name, 'rc': proc.returncode, 'log': log_path,
                     'tail': text.strip().splitlines()[-3:]})
        if proc.returncode != 0:
            result['logs'] = logs
            raise AssertionError('%s 失败（rc=%s），日志：%s' % (name, proc.returncode, log_path))
    result['logs'] = logs
    ok('T-C 批次 1 单测 + 两个 GUI smoke 全部通过', True, True)


# ---------------------------------------------------------------- main

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--tier', default='a', choices=['a', 'b', 'c', 'all'])
    args = parser.parse_args()
    tiers = ['a', 'b', 'c'] if args.tier == 'all' else [args.tier]
    result['tiers'] = tiers
    try:
        if 'a' in tiers:
            tier_a()
        if 'b' in tiers:
            tier_b()
        if 'c' in tiers:
            tier_c()
        result['status'] = 'passed'
        rc = 0
    except Exception as exc:                 # noqa: BLE001  第一处未预期错误即停
        result['status'] = 'failed'
        result['error'] = str(exc)
        rc = 1
    path = sim_env.write_result('verify-' + '-'.join(tiers), result)
    print('RESULT', path)
    print('STATUS', result['status'], 'TESTS', len(result['tests']))
    if result.get('error'):
        print('ERROR', result['error'])
    return rc


if __name__ == '__main__':
    raise SystemExit(main())
