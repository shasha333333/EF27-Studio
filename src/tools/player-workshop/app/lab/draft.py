# -*- coding: utf-8 -*-
r"""统一内存草稿模型（`ef27-draft-v1`）：纯数据 + lab 侧规则。

设计（2026-12-13 与用户确认）：

  · **一个 Draft**：向导 / 数据页 / 卡面页 / 建模区域共享同一个对象；只在内存，不落盘。
  · **一个字段一个数据源**：11 项建模值不单独存，`model_view()` 直接映射 `appearance.fields`
    里的 `MODEL_KEYS`（同一批位，见 fields.MODEL_NIBBLES）。
  · **一个业务层**：检索后的预填充、身份解析、值域校验、CLI 参数组装都在这里；
    GUI 只负责展示与收集输入。
  · **一个提交事务**：`add_args()` 同时服务 dry-run 与正式提交（见 commit.py）。

三个数据来源互相独立（可以恰好是同一张卡，但不做假设）：

    prefill.from_card      26 属性 / 39 记录字段 / 技能 / Com / 适性
    appearance.from_card   外观 107 字段
    save.from_card         存档 payload（决定有没有卡框）

代表卡规则（用户 2026-12-13 定）：同 Person、同设计 → OVR 降序 → 卡号升序取第一张；
调 `store.resolve_person_template`，没有就回退默认档（**不跨设计借**）。
"""
import json
import os
import time
from dataclasses import dataclass, field

import appearance
import config
import fields
import store
import textutil

SCHEMA = 'ef27-draft-v1'
RANGES_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                           'data', 'appearance-ranges.json')

# 建模区域 11 项 = appearance 前 11 字段（fields.MODEL_NIBBLES 写的就是这些位）
MODEL_KEYS = ('neck_length', 'neck_size', 'shoulder_height', 'shoulder_width', 'chest',
              'waist', 'arm_size', 'arm_length', 'thigh_size', 'calf_size', 'leg_length')
# 批次 2：语义未确认，只读展示，不随真卡 update 写回；组件快照仍记录原始值
EXPERIMENTAL_RECORD_FIELDS = set(fields.READONLY_RECORD_FIELDS)
MODEL_LABELS = {'neck_length': '颈长', 'neck_size': '颈围', 'shoulder_height': '肩高',
                'shoulder_width': '肩宽', 'chest': '胸围', 'waist': '腰围',
                'arm_size': '手臂', 'arm_length': '臂长', 'thigh_size': '大腿',
                'calf_size': '小腿', 'leg_length': '腿长'}

# 数据页 39 项记录字段（禁写的 4 项不在组里，单独展示）
RECORD_GROUPS = (
    ('身体', ('height', 'weight', 'age')),
    ('位置', ('position', 'foot', 'wf_usage', 'wf_acc')),
    ('状态', ('form', 'injury', 'celebration', 'theme')),
    ('风格', ('style_in', 'style_out', 'lean_dribble', 'lean_run',
              'arm_dribble', 'arm_run')),
    ('合同 / 身份', ('youth_id', 'club', 'club2', 'contract', 'loan',
                 'market_value', 'legacy_fee', 'nation', 'nation2', 'nat_apps')),
    ('特殊', ('strength_a', 'strength_b', 'booster0', 'booster1', 'booster2',
              'nat_card', 'golden_ball', 'hand', 'fk_pose', 'corner_pose',
              'penalty_pose', 'dribble_anim')),
)
RECORD_LABELS = {
    'height': '身高 cm', 'weight': '体重 kg', 'age': '年龄',
    'position': '主位置', 'foot': '惯用脚', 'wf_usage': '弱足频率', 'wf_acc': '弱足精度',
    'form': '状态波动', 'injury': '抗受伤', 'celebration': '庆祝动作', 'theme': '特殊主题',
    'style_in': '持球风格', 'style_out': '无球风格',
    'lean_dribble': '带球前倾', 'lean_run': '跑动前倾',
    'arm_dribble': '带球手臂', 'arm_run': '跑动手臂',
    'youth_id': '青年队 id', 'club': '俱乐部', 'club2': '俱乐部 2',
    'contract': '合同到期', 'loan': '租借到期', 'market_value': '市场价值',
    'legacy_fee': 'legacy 费用', 'nation': '国籍', 'nation2': '第二国籍',
    'nat_apps': '国家队出场',
    'strength_a': '强弱 A', 'strength_b': '强弱 B',
    'booster0': '增能槽 1', 'booster1': '增能槽 2', 'booster2': '增能槽 3',
    'nat_card': '国家队卡', 'golden_ball': '金球', 'hand': '惯用手',
    'fk_pose': '任意球姿态', 'corner_pose': '角球姿态', 'penalty_pose': '点球姿态',
    'dribble_anim': '带球动作',
}
# 官方实测（2026-12-13 全量复核）的"软"域：只提示，不阻止
SOFT_RANGES = {'height': (155, 206), 'weight': (41, 113), 'age': (15, 50)}
ALL_RECORD_KEYS = tuple(key for _label, keys in RECORD_GROUPS for key in keys)
INDEX_TO_ATTR = {index: name for name, index in store.ATTR_INDEX.items()}


@dataclass
class Draft:
    """纯数据容器：没有校验/写盘逻辑（那些都在本模块的函数与 commit.py）。"""
    schema: str = SCHEMA
    created: str = ''
    mode: str = 'draft'                 # draft / card（真卡编辑）
    card_id: int = None

    # 身份
    name: str = ''
    short: str = ''
    style: int = 0x50
    style_touched: bool = False        # 向导里是否明确点选过设计
    agent: int = 0
    agent_mode: str = 'auto'            # auto / manual
    design_name: str = ''
    subtype: str = None

    # 检索（只读）与策略
    search: dict = field(default_factory=dict)      # {query,hit,person,name,cards}
    person_mode: str = 'reuse'                      # reuse / new
    person_final: int = None

    # 四个来源分开管理（2026-12-13 第二批整改）：
    #   data_from     球员数据（普卡 / 用户明确选的特殊卡 / None=默认档）
    #   appearance_from  外观 107 字段
    #   save_from     存档 payload
    #   art_from      卡面资源来源（头像/五层图；真正发布由 T3 决定）
    data_mode: str = 'default'          # base / special / default
    data_from: int = None
    art_from: int = None
    original: dict = field(default_factory=dict)   # 真卡装载时的原始快照
    prefill: dict = field(default_factory=lambda: {
        'mode': 'default', 'data_from': None, 'from_card': None})
    appearance_mode: str = 'default'
    appearance_from: int = None
    save_mode: str = 'blank'
    save_from: int = None

    # 数据
    record: dict = field(default_factory=dict)
    apt: dict = field(default_factory=dict)
    abilities: dict = field(default_factory=dict)
    skills: list = field(default_factory=list)
    com: list = field(default_factory=list)
    appearance: dict = field(default_factory=dict)

    # 资源 / 其他
    face: dict = field(default_factory=dict)
    conv: dict = field(default_factory=lambda: {'from_card': None, 'hash': None})
    images: dict = field(default_factory=dict)
    layout: dict = field(default_factory=dict)
    sources: dict = field(default_factory=dict)
    dirty: bool = False


# ---------------------------------------------------------------- cpk 表（进程内缓存）

_TABLES = None
_TABLES_KEY = None
_CPK_PATH = None


def _tables_key():
    """缓存键：cpk 路径 + size + mtime_ns。任何写入（本进程/GUI/CLI/commit）后自动失效。"""
    global _CPK_PATH
    if _CPK_PATH is None:
        _CPK_PATH = os.path.abspath(store.live_path())
    try:
        st = os.stat(_CPK_PATH)
        return (os.path.normcase(_CPK_PATH), int(st.st_size), int(st.st_mtime_ns))
    except OSError:
        return ('', 0, 0)


def tables(refresh=False):
    """(ids, praw, vraw, araw)；一次读包，cpk 变了（size/mtime）自动重读。"""
    global _TABLES, _TABLES_KEY
    key = _tables_key()
    if _TABLES is None or refresh or key != _TABLES_KEY:
        c = store.read_cpk()
        nc = store._nc()
        praw = nc.unwrap(c.read(store.PLAYER))
        _TABLES = {
            'ids': store.player_ids(praw),
            'praw': praw,
            'vraw': nc.unwrap(c.read(store.VD)),
            'araw': nc.unwrap(c.read(store.APPEARANCE)),
        }
        _TABLES_KEY = key
    return _TABLES


def refresh():
    """作者更新整包后手动清缓存（GUI 的「刷新」按钮可调）。"""
    global _TABLES, _TABLES_KEY, _CPK_PATH
    _TABLES = None
    _TABLES_KEY = None
    _CPK_PATH = None


def design_styles():
    """cpk 里实际存在的设计码（升序）。"""
    return sorted({store.split_id(cid)['style'] for cid in tables()['ids']})


NEW_CARD_DESIGNS = (0x50, 0x51, 0x61)


def design_choices(allowed=None):
    """GUI 下拉用：已知设计给友好名，其余用 store 的设计码。

    `allowed` 只给新建卡向导用；编辑已有卡/全量列表仍可不传。
    """
    friendly = {0x50: 'EPIC 0500', 0x51: 'BT 0501', 0x61: 'ST 0601'}
    styles = design_styles()
    if allowed:
        styles = [s for s in styles if s in allowed]
    return [(friendly.get(style) or store.design_label(style), style)
            for style in styles]


# ---------------------------------------------------------------- 读一张卡的三层数据

def _record_at(card_id):
    data = tables()
    ids = data['ids']
    if card_id not in ids:
        return None
    i = ids.index(card_id)
    return data['praw'][i * store.PLAYER_REC:(i + 1) * store.PLAYER_REC]


def _appearance_at(card_id):
    data = tables()
    ids = data['ids']
    if card_id not in ids:
        return None
    i = ids.index(card_id)
    at = i * store.APP_REC
    return data['araw'][at:at + store.APP_REC]


def _vd_name(card_id):
    data = tables()
    vids = store.vd_ids(data['vraw'])
    if card_id not in vids:
        return ''
    i = vids.index(card_id)
    slot = data['vraw'][i * store.VD_SLOT:(i + 1) * store.VD_SLOT]
    raw = slot[12:56].split(b'\x00')[0]
    return raw.decode('ascii', 'replace').strip()


def _abilities_of(record):
    """26 项能力：显示值 = 存储值 - bias（bias 为负 → 官方等价 40..99）。"""
    value = int.from_bytes(record, 'little')
    out = {}
    for index, (bit, width, bias) in fields.ABILITY_BITS.items():
        name = INDEX_TO_ATTR.get(int(index))
        if name is None:
            continue
        stored = (value >> bit) & ((1 << width) - 1)
        out[name] = stored - bias
    return out


def _skills_of(record):
    value = int.from_bytes(record, 'little')
    return sorted(name for name, bit in fields.SKILL_BITS.items()
                  if (value >> bit) & 1 and name not in fields.RESERVED_SKILLS)


def _com_of(record):
    value = int.from_bytes(record, 'little')
    return sorted(name for name, bit in fields.COM_SKILLS.items() if (value >> bit) & 1)


def _apt_of(record):
    value = int.from_bytes(record, 'little')
    return {key: (value >> bit) & ((1 << width) - 1)
            for key, (bit, width) in fields.APT_BITS.items()}


def _field_value(record, key):
    bit, width, bias = fields.FIELDS[key]
    return ((int.from_bytes(record, 'little') >> bit) & ((1 << width) - 1)) - bias


def read_card_data(card_id):
    """把一张卡读成草稿数据（记录 / 适性 / 能力 / 技能 / Com / 外观 / 设计名）。"""
    record = _record_at(card_id)
    if record is None:
        return None
    block = _appearance_at(card_id) or appearance.default_block()
    return {
        'record': {key: _field_value(record, key) for key in ALL_RECORD_KEYS},
        'apt': _apt_of(record),
        'abilities': _abilities_of(record),
        'skills': _skills_of(record),
        'com': _com_of(record),
        'appearance': appearance.read(block),
        'design_name': _vd_name(card_id),
    }


# ---------------------------------------------------------------- 默认档 / 代表卡

def default_data(style=0x50):
    """未命中 Person / 同设计没有卡时的默认数据档（零基线 + 默认外观）。"""
    record = {key: 0 for key in ALL_RECORD_KEYS}
    # 身高/体重/年龄有显示域（bias），0 会越界；给一个中性成年球员值。
    # strength_a/b 是“特殊设计卡”标记：CLI 零基线默认 8/12，GUI 也必须一致
    # （2026-12-13 第二批整改：之前 GUI 显式写 0，绕过了 CLI 默认值）。
    record.update({'height': 175, 'weight': 70, 'age': 25,
                   'strength_a': 8, 'strength_b': 12})
    return {
        'record': record,
        'apt': {key: 0 for key in fields.APT_BITS},
        'abilities': {name: 40 for name in store.ATTR_INDEX},      # 40 = 官方下限
        'skills': [],
        'com': [],
        'appearance': appearance.read(appearance.default_block()),
        'design_name': '',
    }


def representative_card(person, style, managed=None):
    """代表卡：同 Person、同设计 → OVR 降序 → 卡号升序（复用 store 的现有排序）。"""
    card = store.resolve_person_template(person, style,
                                         ids=tables()['ids'],
                                         managed=managed if managed is not None else set(store.managed_ids()))
    return int(card['card_id']) if card else None


def _apply_data(draft, data, source):
    """只写“数据”这一组（记录/适性/能力/技能/Com），不碰外观/存档/卡面。"""
    draft.record = dict(data['record'])
    draft.apt = dict(data['apt'])
    draft.abilities = dict(data['abilities'])
    draft.skills = list(data['skills'])
    draft.com = list(data['com'])
    draft.sources = {}
    for key in draft.record:
        draft.sources['record.' + key] = source
    for key in draft.apt:
        draft.sources['apt.' + key] = source
    for key in draft.abilities:
        draft.sources['abilities.' + key] = source
    draft.sources['skills'] = source
    draft.sources['com'] = source


def _apply_appearance(draft, card_id=None, mode='default'):
    """外观来源独立：人物卡外观 / 默认外观档；不改记录字段。"""
    if card_id is not None:
        data = read_card_data(int(card_id))
        if data is not None:
            draft.appearance = dict(data['appearance'])
            draft.appearance_mode = 'person_card'
            draft.appearance_from = int(card_id)
            for key in draft.appearance:
                draft.sources['appearance.' + key] = 'person_card'
            return
    draft.appearance = dict(appearance.read(appearance.default_block()))
    draft.appearance_mode = mode if mode in ('default', 'custom') else 'default'
    draft.appearance_from = None
    for key in draft.appearance:
        draft.sources['appearance.' + key] = 'default'


def _set_art_source(draft, card_id):
    """卡面资源来源单独记录；`prefill.from_card` 保留为 commit T3 的兼容别名。"""
    draft.art_from = int(card_id) if card_id else None
    draft.prefill['from_card'] = draft.art_from


def set_art_source(draft, card_id):
    """向导/UI 明确指定卡面来源卡（不改数据/外观/存档来源）。"""
    _set_art_source(draft, card_id)
    draft.dirty = True
    return draft


def card_face_source(draft):
    """返回 (kind, card_id)：kind = 'user-images' / 'card' / 'none'。

    与 `commit._stage_art` 的读取顺序保持一致：用户图片 → save_from → prefill.from_card。
    这是**只读检查**，不触发 T3。
    """
    if draft.images:
        return 'user-images', None
    src = draft.save_from or draft.prefill.get('from_card')
    if src:
        return 'card', int(src)
    return 'none', None


def _fill_from(draft, data, data_from, source, data_mode=None):
    """填“数据 + 来源”；外观/存档/卡面由调用方分别设置，禁止一键套模板。"""
    _apply_data(draft, data, source)
    draft.data_from = int(data_from) if data_from else None
    draft.data_mode = data_mode or ('base' if data_from else 'default')
    draft.prefill = {'mode': source, 'data_from': draft.data_from,
                     'from_card': draft.art_from, 'data_mode': draft.data_mode}
    return draft


def _merge_data(draft, data, source):
    """把一份数据并进已有草稿：只覆盖非 user 来源的数据字段。"""
    for group in ('record', 'apt', 'abilities'):
        cur = getattr(draft, group) or {}
        merged = {}
        for key, value in data[group].items():
            path = group + '.' + key
            if draft.sources.get(path) == 'user' and key in cur:
                merged[key] = cur[key]
            else:
                merged[key] = value
                draft.sources[path] = source
        setattr(draft, group, merged)

    for attr, key in (('skills', 'skills'), ('com', 'com')):
        if draft.sources.get(key) != 'user':
            setattr(draft, attr, list(data[key]))
            draft.sources[key] = source
    return draft


def reset_person_data(draft):
    """新建 Person / 未命中时清空旧 Person 的派生来源，回到默认档。"""
    _apply_data(draft, default_data(draft.style), 'default')
    _apply_appearance(draft, None)
    _set_art_source(draft, None)
    draft.data_from = None
    draft.data_mode = 'default'
    draft.save_from = None
    draft.save_mode = 'blank'
    draft.prefill = {'mode': 'default', 'data_from': None,
                     'from_card': None, 'data_mode': 'default'}
    if draft.sources.get('name') != 'user':
        draft.name = ''
        draft.short = ''
        draft.sources['name'] = 'default'
        draft.sources['short'] = 'default'
    if draft.sources.get('design_name') != 'user':
        draft.design_name = ''
        draft.sources['design_name'] = 'default'
    draft.dirty = True
    return draft


def apply_person(draft, person, style=None, query=''):
    """向导换检索对象：更新 search + 按来源规则合并数据（保留 user 字段）。

    2026-12-13 第二批整改：
      · 数据来源优先 `card_id == person` 的普卡；没有普卡就默认档，
        不静默拿特殊卡顶替（用户可在向导里显式选特殊卡，见 `set_data_source`）；
      · 外观/存档/卡面来源分别设置，不从“数据来源”一键复制；
      · 设计名默认空，不再从代表卡 VD 名继承。
    """
    person = int(person)
    style = int(draft.style if style is None else style)
    prev_person = draft.search.get('person') if draft.search.get('hit') else None
    ids = tables()['ids']
    cards = store.person_cards(person, ids=ids)
    hit = bool(cards)
    draft.search = {'query': query, 'hit': hit,
                    'person': person if hit else None,
                    'name': (store.names_table().get(str(person), '') if hit else ''),
                    'cards': [{'card_id': c['card_id'], 'style': c['style'],
                               'agent': c['agent'], 'ovr': c['ovr'],
                               'in_save': c['in_save']} for c in cards]}
    base = store.base_card(person, ids=ids) if hit else None
    data = read_card_data(base) if base else default_data(style)
    source = 'person_card' if base else 'default'
    _merge_data(draft, data, source)
    draft.data_from = int(base) if base else None
    draft.data_mode = 'base' if base else 'default'
    draft.prefill = {'mode': source, 'data_from': draft.data_from,
                     'from_card': draft.art_from, 'data_mode': draft.data_mode}

    # 外观：默认取普卡同一人的外观；用户选过自定义就保留。
    if draft.appearance_mode != 'custom':
        _apply_appearance(draft, base)

    # 卡面/存档来源独立；代表卡只用于“有完整卡面资源”的来源，不参与数据。
    rep = representative_card(person, style) if hit else None
    _set_art_source(draft, rep)
    managed = set(store.managed_ids())
    if rep is not None and int(rep) in managed:
        draft.save_from = int(rep)
        draft.save_mode = 'person_card'
    else:
        draft.save_from = None
        draft.save_mode = 'blank'

    # 名字：已有 Person 默认官方名；用户改过则保留；新建 Person 留空待输入。
    if hit:
        official = store.official_name(person)
        if official and (not draft.name or draft.sources.get('name') != 'user'):
            draft.name = official
            draft.sources['name'] = 'person_card'
            if draft.sources.get('short') != 'user':
                draft.short = official.upper()[:20]
                draft.sources['short'] = 'person_card'
        if not draft.short and draft.name and draft.sources.get('short') != 'user':
            draft.short = draft.name.upper()[:20]
            draft.sources['short'] = 'person_card'
    else:
        if draft.sources.get('name') != 'user':
            draft.name = ''
            draft.sources['name'] = 'default'
        if draft.sources.get('short') != 'user':
            draft.short = ''
            draft.sources['short'] = 'default'

    # 设计名：默认空，用户明确填写才保留
    if draft.sources.get('design_name') != 'user':
        draft.design_name = ''
        draft.sources['design_name'] = 'default'

    if not hit:
        draft.person_mode = 'new'
    elif prev_person != person:
        # 换了检索对象 → 默认回到“复用”；同一个对象重开向导时保留用户上次的选择
        draft.person_mode = 'reuse'
    draft.dirty = True
    return draft


def set_data_source(draft, card_id=None):
    """只改“数据来源”，不得动外观/存档/卡面（特殊卡来源必须显式调用）。"""
    if card_id is None:
        _apply_data(draft, default_data(draft.style), 'default')
        draft.data_from = None
        draft.data_mode = 'default'
        draft.prefill = {'mode': 'default', 'data_from': None,
                         'from_card': draft.art_from, 'data_mode': 'default'}
    else:
        card_id = int(card_id)
        data = read_card_data(card_id)
        if data is None:
            raise RuntimeError('数据来源卡 %d 不在 cpk 里' % card_id)
        _apply_data(draft, data, 'special')
        draft.data_from = card_id
        draft.data_mode = 'special'
        draft.prefill = {'mode': 'special', 'data_from': card_id,
                         'from_card': draft.art_from, 'data_mode': 'special'}
    draft.dirty = True
    return draft


def apply_design(draft, style):
    """换设计：只重算派生（脸组）；不改数据/外观，也不从代表卡继承设计名。"""
    style = int(style)
    draft.style = style
    draft.style_touched = True
    if draft.sources.get('design_name') != 'user':
        draft.design_name = ''
        draft.sources['design_name'] = 'default'
    group = {0x50: 'ep00', 0x51: 'ep01'}.get(style & 0xFF)
    if group and draft.face:
        draft.face['group'] = group
    draft.dirty = True
    return draft


def count_user_edits(draft):
    return sum(1 for value in (draft.sources or {}).values() if value == 'user')


def from_default(style=0x50, name='', short='', agent=0):
    draft = Draft(created=time.strftime('%Y-%m-%dT%H:%M:%S'), style=int(style),
                  name=name, short=short or name.upper()[:20], agent=int(agent or 0))
    _fill_from(draft, default_data(style), None, 'default', data_mode='default')
    _apply_appearance(draft, None)
    _set_art_source(draft, None)
    draft.save_from = None
    draft.save_mode = 'blank'
    draft.design_name = ''
    draft.sources['design_name'] = 'default'
    if name:
        draft.sources['name'] = 'user'
    return draft


def from_person(person, style, query='', search=None):
    """命中 Person：普卡数据预填；同设计没有卡时使用默认档（不跨设计借）。"""
    person = int(person)
    style = int(style)
    draft = Draft(created=time.strftime('%Y-%m-%dT%H:%M:%S'), style=style,
                  style_touched=True,
                  search=dict(search or {'query': query, 'hit': True, 'person': person,
                                         'name': store.names_table().get(str(person), ''),
                                         'cards': []}))
    apply_person(draft, person, style=style, query=query)
    if draft.search.get('hit'):
        draft.person_mode = 'reuse'
    return draft


def from_card(card_id):
    """真卡编辑缓冲：从 live cpk + 存档读完整数据，mode='card'。"""
    card_id = int(card_id)
    data = read_card_data(card_id)
    if data is None:
        raise RuntimeError('卡 %d 不在 live cpk 的 Player.bin 里' % card_id)
    view = store.card_view(card_id)
    info = store.split_id(card_id)
    person = int(view.get('person') or info['person'])
    name = view.get('name') or ''
    if not name or not name.isascii():
        name = store.name_for_card(card_id) or store.official_name(person) or name
    short = view.get('short') or ''
    if not short or not short.isascii():
        short = name.upper()[:20]
    draft = Draft(created=time.strftime('%Y-%m-%dT%H:%M:%S'), mode='card',
                  card_id=card_id, name=name, short=short,
                  style=int(info['style']), style_touched=True,
                  agent=int(info['agent']),
                  person_mode='reuse', person_final=person,
                  design_name=data.get('design_name') or '')
    draft.search = {'query': str(card_id), 'hit': True, 'person': person,
                    'name': store.official_name(person), 'cards': []}
    draft.record = dict(data['record'])
    draft.apt = dict(data['apt'])
    draft.abilities = dict(data['abilities'])
    draft.skills = list(data['skills'])
    draft.com = list(data['com'])
    draft.appearance = dict(data['appearance'])
    draft.data_mode = 'card'
    draft.data_from = card_id
    draft.appearance_mode = 'card'
    draft.appearance_from = card_id
    draft.save_mode = 'card' if card_id in set(store.managed_ids()) else 'blank'
    draft.save_from = card_id if draft.save_mode == 'card' else None
    draft.art_from = card_id
    draft.prefill = {'mode': 'card', 'data_from': card_id,
                     'from_card': card_id, 'data_mode': 'card'}
    draft.sources = {}
    for key in draft.record:
        draft.sources['record.' + key] = 'card'
    for key in draft.apt:
        draft.sources['apt.' + key] = 'card'
    for key in draft.abilities:
        draft.sources['abilities.' + key] = 'card'
    for key in draft.appearance:
        draft.sources['appearance.' + key] = 'card'
    draft.sources['skills'] = 'card'
    draft.sources['com'] = 'card'
    draft.sources['name'] = 'card'
    draft.sources['short'] = 'card'
    draft.sources['design_name'] = 'user' if draft.design_name else 'card'
    draft.original = {
        'record': dict(draft.record), 'apt': dict(draft.apt),
        'abilities': dict(draft.abilities), 'skills': list(draft.skills),
        'com': list(draft.com), 'appearance': dict(draft.appearance),
    }
    return draft


def edit_payload(draft, full=False):
    """真卡 update 的 edit dict。

    full=False（GUI 保存默认）：**只带相对原始快照发生变化的字段**；
      没有变化就是 `{}`。没有变化的 skills/com 不下发（不是空列表）。
    full=True：完整重写——36 记录字段 + 13 适性 + 26 能力 + 107 外观 +
      完整 skills/com，并且 `clear.skills/com=True`（先清后写，不追加）。

    组件 replay 配方不从这里取：`store.update_card` 会从写后的真实
    `Player.bin`/`PlayerAppearance.bin` 生成 39 项完整快照（P0-D）。
    """
    original = getattr(draft, 'original', None) or {}
    full = bool(full or not original)

    record = {}
    for key, value in (draft.record or {}).items():
        if key not in fields.FIELDS or key in fields.LOCKED_FIELDS \
                or key in EXPERIMENTAL_RECORD_FIELDS:
            continue
        if full or (original.get('record') or {}).get(key) != value:
            record[key] = int(value)

    apt = {key: int(value) for key, value in (draft.apt or {}).items()
           if key in fields.APT_BITS
           and (full or (original.get('apt') or {}).get(key) != value)}

    abilities = {}
    for key, value in (draft.abilities or {}).items():
        if key not in store.ATTR_INDEX:
            continue
        if full or (original.get('abilities') or {}).get(key) != value:
            abilities[str(store.ATTR_INDEX[key])] = int(value)

    app = {key: int(value) for key, value in (draft.appearance or {}).items()
           if key in appearance.FIELDS
           and (full or (original.get('appearance') or {}).get(key) != value)}

    skills = list(draft.skills or [])
    com = list(draft.com or [])
    old_skills = list(original.get('skills') or [])
    old_com = list(original.get('com') or [])
    skills_changed = full or skills != old_skills
    com_changed = full or com != old_com
    clear = {}
    if skills_changed:
        clear['skills'] = True
    if com_changed:
        clear['com'] = True

    if full:
        return {'fields': record, 'apt': apt, 'abilities': abilities,
                'skills': skills, 'com': com, 'app': app, 'clear': clear}

    payload = {}
    if record:
        payload['fields'] = record
    if apt:
        payload['apt'] = apt
    if abilities:
        payload['abilities'] = abilities
    if app:
        payload['app'] = app
    if skills_changed:
        payload['skills'] = skills
    if com_changed:
        payload['com'] = com
    if clear:
        payload['clear'] = clear
    return payload


# ---------------------------------------------------------------- 身份解析（person / agent / 卡号）

def free_agent(usage=None):
    return store.pick_agent(*store.AGENT_RANGE, usage=usage or store.agent_usage())


def inspect_identity(draft, taken=None, usage=None):
    """纯计算身份预览：不改 Draft、不占号、不登记。

    2026-12-13 第二批整改：`validate_draft` 必须保持纯校验，身份解析单独放这里；
    `resolve_identity` 只在用户明确刷新/提交时把结果写回 Draft。
    """
    taken = set(taken) if taken is not None else set(store.taken_ids())
    note = []
    agent = draft.agent
    if draft.agent_mode == 'auto' or not agent:
        agent = free_agent(usage)
        if agent != draft.agent:
            note.append('agent 自动分配 %d' % agent)
    person = draft.search.get('person') if draft.person_mode == 'reuse' else None
    mode = draft.person_mode
    if person is None:
        person = store.next_person(draft.style, agent, taken)
        if draft.person_mode == 'reuse':
            note.append('检索没命中 → 改走新建 person %d' % person)
            mode = 'new'
    person = int(person)
    card_id = store.make_id(draft.style, agent, person)
    return {'agent': int(agent), 'person': person, 'card_id': card_id,
            'person_mode': mode, 'note': note}


def resolve_identity(draft, taken=None, usage=None):
    """算出并回填 agent / 最终 person / 卡号（只应在明确刷新/提交时调用）。"""
    res = inspect_identity(draft, taken=taken, usage=usage)
    draft.agent = res['agent']
    draft.person_final = res['person']
    if res['person_mode'] == 'new' and draft.person_mode == 'reuse':
        draft.person_mode = 'new'
    return res


def model_view(draft):
    return {key: int(draft.appearance.get(key) or 0) for key in MODEL_KEYS}


def set_model(draft, key, value):
    if key not in MODEL_KEYS:
        raise RuntimeError('不是建模字段：%s' % key)
    draft.appearance[key] = int(value)
    draft.sources['appearance.' + key] = 'user'


# ---------------------------------------------------------------- 值域 / 校验

def field_bits(key):
    """记录字段的 (硬下限, 硬上限)：位宽换算成显示值。"""
    bit, width, bias = fields.FIELDS[key]
    return (0 - bias, (1 << width) - 1 - bias)


def field_soft(key):
    return SOFT_RANGES.get(key)


def appearance_hard(key):
    _bit, width, _cat, _name = appearance.FIELDS[key]
    return 0, (1 << width) - 1


_RANGES_DOC = None
_LIVE_SHA_CACHE = {}


def appearance_ranges():
    global _RANGES_DOC
    if _RANGES_DOC is None:
        try:
            with open(RANGES_FILE, encoding='utf-8') as fh:
                _RANGES_DOC = json.load(fh)
        except (OSError, ValueError):
            _RANGES_DOC = {}
    return _RANGES_DOC


def live_sha():
    """live cpk 的 SHA256，按 (path,size,mtime) 缓存；避免每次校验读 350MB。"""
    path = store.live_path()
    try:
        st = os.stat(path)
        key = (path, int(st.st_size), int(st.st_mtime))
    except OSError:
        key = (path, 0, 0)
    hit = _LIVE_SHA_CACHE.get(key)
    if hit is not None:
        return hit
    value = store.sha256(path)
    _LIVE_SHA_CACHE.clear()
    _LIVE_SHA_CACHE[key] = value
    return value


def validate_draft(draft, taken=None, usage=None, resolved=None):
    """纯校验：只读 Draft，不解析/不修改身份；返回 errors/warnings/resolved 预览。

    2026-12-13 第二批整改：GUI 的页面切换/普通预览调用它时不得产生副作用；
    `resolve_identity()` 才是把身份写回 Draft 的唯一入口。
    """
    errors, warnings = [], []
    taken_set = set(taken) if taken is not None else set(store.taken_ids())

    # 身份
    if not (draft.name or '').strip():
        errors.append('名字不能为空')
    if not (draft.short or '').strip():
        errors.append('短名不能为空')
    if not 0 <= int(draft.style) <= 0xFF:
        errors.append('设计码超范围（0~255）')
    if draft.design_name and (not draft.design_name.isascii() or len(draft.design_name) > 44):
        errors.append('设计名必须 ASCII 且 ≤44 字符（VD 槽只有 44 B）')

    try:
        if getattr(draft, 'mode', 'draft') == 'card':
            resolved = resolved or {
                'agent': int(draft.agent or 0),
                'person': int(draft.person_final or 0),
                'card_id': int(draft.card_id or 0),
                'person_mode': 'card', 'note': []}
        else:
            resolved = resolved or inspect_identity(draft, taken=taken_set, usage=usage)
    except Exception as exc:                       # noqa: BLE001  分配失败也算校验错误
        errors.append('身份分配失败：%s' % exc)
        resolved = {}

    if getattr(draft, 'mode', 'draft') != 'card':
        if draft.search.get('hit') and draft.person_mode == 'reuse' and not draft.search.get('person'):
            errors.append('检索结果里没有 person，不能复用')
        if not draft.search.get('hit') and draft.person_mode == 'reuse':
            errors.append('没有命中 Person，只能新建')

    if resolved and getattr(draft, 'mode', 'draft') != 'card':
        if draft.person_mode == 'new' or resolved.get('person_mode') == 'new':
            lo, hi = config.person_range()
            if not lo <= resolved['person'] <= hi:
                errors.append('新 person %d 不在配置号段 %d..%d'
                              % (resolved['person'], lo, hi))
        if resolved['card_id'] in taken_set:
            errors.append('卡号 %d 已被占用（cpk / 存档 / 组件）' % resolved['card_id'])

    # 数据来源标记（特殊卡必须显式；默认档也要提示）
    if draft.data_mode == 'special' and draft.data_from is not None:
        warnings.append('数据来源：用户选择的特殊卡 %d（不是普卡）' % draft.data_from)
    elif draft.data_mode == 'default' and draft.search.get('hit'):
        warnings.append('数据来源：默认数据档（没有可用普卡）')
    if card_face_source(draft)[0] == 'none':
        warnings.append('卡面来源：没有用户图片，也没有可借的卡面来源；'
                        '真正生成会在 T3 失败（请到卡面页补图或指定来源卡）')

    # 记录字段
    for key, value in (draft.record or {}).items():
        if key not in fields.FIELDS:
            errors.append('未知记录字段 %s' % key)
            continue
        if key in fields.LOCKED_FIELDS:
            errors.append('%s 禁写：%s' % (key, fields.LOCKED_FIELDS[key]))
            continue
        lo, hi = field_bits(key)
        try:
            value = int(value)
        except (TypeError, ValueError):
            errors.append('%s 不是整数' % key)
            continue
        if not lo <= value <= hi:
            errors.append('%s 超出位宽域 %d..%d' % (key, lo, hi))
            continue
        soft = field_soft(key)
        if soft and not soft[0] <= value <= soft[1]:
            warnings.append('%s=%d 超官方常见域 %d..%d' % (key, value, soft[0], soft[1]))
        try:
            fields.check_write(key, value)
        except RuntimeError as exc:
            errors.append(str(exc))

    # 适性 0..2（位宽 2，但 47,594 条官方记录从未出现 3）
    for key, value in (draft.apt or {}).items():
        if key not in fields.APT_BITS:
            errors.append('未知位置适性 %s' % key)
        elif not 0 <= int(value) <= 2:
            errors.append('apt.%s 只能用 0..2' % key)

    # 能力 40..99
    for key, value in (draft.abilities or {}).items():
        if key not in store.ATTR_INDEX:
            errors.append('未知能力 %s' % key)
        elif not 40 <= int(value) <= 99:
            errors.append('ability.%s 只能用 40..99' % key)

    for name in draft.skills or []:
        if name not in fields.SKILL_BITS:
            errors.append('未知技能 %s' % name)
        elif name in fields.RESERVED_SKILLS:
            errors.append('%s 是预留技能（游戏显示 dummy）' % name)
    for name in draft.com or []:
        if name not in fields.COM_SKILLS:
            errors.append('未知 Com Skill %s' % name)

    # 外观：硬域必查；软域参考官方范围表（cpk 变了要提示过期）
    ranges = appearance_ranges()
    cpk_sha = live_sha()
    if ranges and ranges.get('source_cpk_sha256') not in (None, cpk_sha):
        warnings.append('外观范围表基于 %s，当前 cpk %s —— 软域可能过期'
                        % (str(ranges.get('source_cpk_sha256'))[:12], cpk_sha[:12]))
    soft = (ranges.get('ranges') or {})
    for key, value in (draft.appearance or {}).items():
        if key not in appearance.FIELDS:
            errors.append('未知外观字段 %s' % key)
            continue
        lo, hi = appearance_hard(key)
        if not lo <= int(value) <= hi:
            errors.append('%s 超出位宽域 %d..%d' % (key, lo, hi))
            continue
        item = soft.get(key)
        if item and item.get('min') is not None and not item['min'] <= int(value) <= item['max']:
            warnings.append('%s=%d 超官方样本域 %s..%s'
                            % (key, value, item['min'], item['max']))

    if draft.save_from is not None and int(draft.save_from) not in set(store.managed_ids()):
        errors.append('存档来源卡 %d 不在 managed_cards 里' % draft.save_from)

    return {'errors': errors, 'warnings': warnings, 'resolved': resolved}


# ---------------------------------------------------------------- CLI 参数组装（唯一写点）

def add_args(draft, dry_run=False, resolved=None):
    """草稿 → `工坊CLI.cmd add` 参数列表；dry-run 与正式提交必须用同一份。

    真卡编辑（mode='card'）禁止走 add；必须用 store.update_card。
    """
    if getattr(draft, 'mode', 'draft') == 'card':
        raise RuntimeError('真卡编辑不能走 add --scratch；请使用 store.update_card')
    resolved = resolved or resolve_identity(draft)
    fallback = 'PLAYER%s' % (resolved.get('person') or draft.person_final or '')
    name = textutil.ascii_name(draft.name, fallback)
    short = textutil.ascii_short(draft.short or draft.name, fallback)
    args = ['add', '--scratch',
            '--name', name,
            '--short', short,
            '--style', str(int(draft.style)),
            '--agent', str(int(resolved['agent'])),
            '--person', str(int(resolved['person']))]
    if draft.design_name:
        args += ['--design-name', draft.design_name]
    if draft.subtype:
        args += ['--subtype', str(draft.subtype)]

    for key in ALL_RECORD_KEYS:
        if key in (draft.record or {}):
            args += ['--set', '%s=%d' % (key, int(draft.record[key]))]
    for key, value in (draft.apt or {}).items():
        args += ['--set', 'apt.%s=%d' % (key, int(value))]
    for key, value in (draft.abilities or {}).items():
        args += ['--set', 'ability.%s=%d' % (key, int(value))]

    args += ['--clear', 'skills']
    for name in (draft.skills or []):
        args += ['--set', 'skill.%s' % name]
    args += ['--clear', 'com']
    for name in (draft.com or []):
        args += ['--set', 'com.%s' % name]

    # 107 项外观全量写（建模 11 项已经在其中，不再单独发 --set model）
    for key, value in (draft.appearance or {}).items():
        args += ['--set', 'app.%s=%d' % (key, int(value))]

    if draft.appearance_from is not None:
        args += ['--appearance-from', str(int(draft.appearance_from))]
    if draft.save_mode == 'person_card' and draft.save_from is not None:
        args += ['--save-from', str(int(draft.save_from))]
    conv = draft.conv or {}
    if conv.get('from_card') is not None:
        args += ['--conv-from', str(int(conv['from_card']))]
    elif conv.get('hash'):
        args += ['--conv-hash', str(conv['hash'])]

    if dry_run:
        args += ['--dry-run']
    args += ['--json']
    return args


def source_of(draft, path):
    return draft.sources.get(path) or 'default'


def set_value(draft, path, value, source='user'):
    """写一个字段（`record.height` / `apt.CF` / `abilities.speed` / `appearance.hair_color_r`）。"""
    group, _, key = path.partition('.')
    if group == 'record':
        if key not in fields.FIELDS:
            raise RuntimeError('未知记录字段 %s' % key)
        draft.record[key] = int(value)
    elif group == 'apt':
        draft.apt[key] = int(value)
    elif group == 'abilities':
        draft.abilities[key] = int(value)
    elif group == 'appearance':
        if key not in appearance.FIELDS:
            raise RuntimeError('未知外观字段 %s' % key)
        draft.appearance[key] = int(value)
    else:
        raise RuntimeError('未知字段组 %s' % group)
    draft.sources[path] = source
    draft.dirty = True
