"""已解字段 → 记录位 / 外观 nibble / 存档 parameters 的读写。

原则：已解字段可写；未解位一律保持模板原样（克隆时原样复制）。

记录字段表（bit, width, bias）来自 studio\\pc-resources 的 native map；
技能/能力/Com Skill 的位表同目录；参数同步用 catalog.json。
"""

import json
import os
import sys

LAB_DIR = os.path.dirname(os.path.abspath(__file__))
_APP = os.path.dirname(LAB_DIR)
if _APP not in sys.path:
    sys.path.insert(0, _APP)
import roots

ROOT = str(roots.GAME_ROOT)
PC_RES = os.path.join(ROOT, 'studio', 'pc-resources')


def _load(name):
    with open(os.path.join(PC_RES, name), encoding='utf-8-sig') as fh:
        return json.load(fh)


_f = _load('native-player-fields.json')
_ab = _load('native-ability-bits.json')
_sk = _load('native-skill-bits.json')
_ct = _load('catalog.json')

# name -> (bit, width, bias)  stored = value + bias
FIELDS = {
    # --- 记录头（定稿 2026-12-13）---
    'youth_id': (0, 32, 0),
    'club2': (32, 32, 0),
    'club': (_f['club']['bit'], _f['club']['width'], 0),
    # --- 卡级元数据 ---
    'contract': (160, 25, 0),
    'fk_pose': (187, 5, 0),
    'loan': (192, 25, 0),
    'corner_pose': (219, 4, 0),
    'market_value': (224, 22, 0),
    'legacy_fee': (256, 24, 0),
    'booster1': (288, 10, 0),
    'booster2': (298, 10, 0),
    'booster0': (308, 10, 0),
    'nation2': (320, 9, 0),
    'nat_apps': (338, 9, 0),
    'arm_dribble': (347, 4, 0),
    'theme': (361, 6, 0),
    'arm_run': (380, 4, 0),
    'gk_flag': (415, 1, 0),
    'penalty_pose': (560, 3, 0),
    'lean_dribble': (563, 2, 0),
    'strength_a': (565, 4, 0),
    'lean_run': (569, 2, 0),
    'strength_b': (571, 4, 0),
    # 未解位（2026-12-13 统计：strA=8 的卡 98.5% 有 VD 设计名 → 疑似“特殊设计卡”标记）
    'unk368': (368, 4, 0),
    'unk446': (446, 2, 0),
    'dribble_anim': (600, 2, 0),
    'nat_card': (626, 1, 0),
    'golden_ball': (629, 1, 0),
    'hand': (648, 1, 0),
    # --- 球员属性 ---
    'height': (_f['height_cm']['bit'], _f['height_cm']['width'], -100),
    'weight': (_f['weight_kg']['bit'], _f['weight_kg']['width'], -30),
    'nation': (_f['nationality']['bit'], _f['nationality']['width'], 0),
    'age': (_f['age']['bit'], _f['age']['width'], -10),
    'foot': (_f['foot']['bit'], _f['foot']['width'], 0),
    'wf_usage': (_f['weak_foot_usage']['bit'], _f['weak_foot_usage']['width'], 0),
    'wf_acc': (_f['weak_foot_accuracy']['bit'], _f['weak_foot_accuracy']['width'], 0),
    'form': (_f['form']['bit'], _f['form']['width'], 0),
    'injury': (_f['injury_resistance']['bit'], _f['injury_resistance']['width'], 0),
    'position': (_f['position']['bit'], _f['position']['width'], 0),
    'style_in': (_f['style.in_possession']['bit'], _f['style.in_possession']['width'], 0),
    'style_out': (_f['style.out_of_possession']['bit'], _f['style.out_of_possession']['width'], 0),
    'celebration': (_f['celebration']['bit'], _f['celebration']['width'], 0),
    # 566..568 嵌在 strength_a(565..568) 里：两个都写会互相覆盖，只设其一
    'rarity': (566, 3, 0),
}

# 主位置码表（记录 556..559 / parameters[0] 共用；**不是** catalog APTITUDES 顺序）
POSITION_CODES = {'GK': 0, 'CB': 1, 'LB': 2, 'RB': 3, 'DMF': 4, 'CMF': 5, 'LM': 6, 'RM': 7,
                  'AMF': 8, 'LWF': 9, 'RWF': 10, 'SS': 11, 'CF': 12}
POSITION_NAMES = {v: k for k, v in POSITION_CODES.items()}

APTITUDES = list(_ct['APTITUDES'])              # CF,SS,LWF,RWF,AMF,DMF,CMF,LMF,RMF,CB,LB,RB,GK
APT_BITS = {k[9:]: (v['bit'], v['width']) for k, v in _f.items() if k.startswith('aptitude.')}
ABILITY_BITS = {int(k): (v['bit'], v['width'], -v.get('bias', 40)) for k, v in _ab.items()}
SKILL_NAMES = list(_ct['SKILL_NAMES'])
SKILL_LABELS = {int(k): v for k, v in (_ct.get('SKILL_LABELS') or {}).items()}
SKILL_LABELS_BY_NAME = {SKILL_NAMES[idx]: label for idx, label in SKILL_LABELS.items()
                        if idx < len(SKILL_NAMES)}
SKILL_BITS = {}
for sid, info in _sk.items():
    idx = int(sid)
    name = SKILL_NAMES[idx] if idx < len(SKILL_NAMES) else str(idx)
    SKILL_BITS[name] = info['bit']
SKILL_BITS_BY_ID = {int(k): v['bit'] for k, v in _sk.items()}
PARAM_BY_SKILL = {int(k): int(v) for k, v in _ct['PARAMETER_BY_SKILL'].items()}
# eFootball 2027 的预留/占位技能：名字在表里，但游戏里显示 dummy，不能当正常技能用
RESERVED_SKILLS = {'AMAZON', 'THAMES', 'CONGO'}


def skill_label(name):
    """内部英文技能名 → 中文显示名；没有映射时原样返回。"""
    return SKILL_LABELS_BY_NAME.get(str(name), name)

# Com Skills（AI Playing Styles）
COM_SKILLS = {
    'trickster': 616, 'mazing_run': 625, 'long_ranger': 647, 'incisive_run': 650,
    'speeding_bullet': 675, 'long_ball_expert': 680, 'lone_wolf': 687, 'early_cross': 351,
}

_BOOSTER_NAMES = None
def booster_label(value):
    """增能编号 → 显示名；未命中时回退为原始数字。"""
    global _BOOSTER_NAMES
    if _BOOSTER_NAMES is None:
        try:
            with open(os.path.join(_APP, 'data', 'booster-names.json'), encoding='utf-8') as fh:
                _BOOSTER_NAMES = json.load(fh).get('names') or {}
        except (OSError, ValueError):
            _BOOSTER_NAMES = {}
    try:
        num = int(value)
    except (TypeError, ValueError):
        return str(value)
    if num == 0:
        return '空槽'
    name = _BOOSTER_NAMES.get(str(num))
    return '%s · %d' % (name, num) if name else str(num)

# 存档 parameters 下标
PARAM = {
    'age': 46, 'height': 47, 'weight': 48, 'form': 41, 'injury': 42,
    'wf_acc': 33, 'wf_usage': 45, 'foot': 43, 'position': 0,
    'style_in': 61, 'style_out': 62,
}
PAYLOAD_KEYS = {
    'nation': '_nation_id', 'rarity': 'default_rarity', 'club': 'initial_base_team_id',
}

MODEL_NIBBLES = (16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26)   # appearance block nibble 下标

# ---------------------------------------------------------------- 写入门禁
#
# 2026-12-13 实测后加的：位段没定 / 与别的字段重叠的，**禁止写**（仍然可以读，show 会显示），
# 以及只用官方卡统计出来的**有效域**（越域会让游戏显示空白或冒出奇怪的标签）。

LOCKED_FIELDS = {
    'gk_flag': 'bit 415 其实是 GK 适性(414..415)的高位，写它会改坏 apt.GK',
    'rarity': '566..568 被 strength_a(565..568) 覆盖，两个写会互相打架',
    'unk368': '未解位（4 bit，A/B 无可见差异）',
    'unk446': '未解位（2 bit，A/B 无可见差异）',
}

# 批次 2 P0-D：两个字段口径必须分开——
#   · 真卡 write edit：36 项（实验字段不开放用户写入）
#   · 组件 replay snapshot：39 项（含实验字段的原始值，只记录、不开放用户编辑）
READONLY_RECORD_FIELDS = ('nation2', 'club2', 'youth_id')
RECORD_SNAPSHOT_KEYS = tuple(k for k in FIELDS if k not in LOCKED_FIELDS)        # 39
RECORD_WRITE_KEYS = tuple(k for k in RECORD_SNAPSHOT_KEYS
                          if k not in READONLY_RECORD_FIELDS)                    # 36

RANGES = {                       # 47,592 条官方卡实测（排除自制卡）
    'form': (0, 2),              # 写 3 → 游戏空白
    'injury': (0, 2),
    'theme': (0, 33),            # 写 63 会让卡片多出奇怪标签
    'celebration': (0, 342),
    'dribble_anim': (0, 2),
    'strength_a': (0, 9),
    'arm_dribble': (0, 9),
    'arm_run': (0, 9),
    'fk_pose': (0, 19),
    'corner_pose': (0, 9),
    'penalty_pose': (0, 7),
    'nat_apps': (0, 300),
}


def check_write(name, value):
    """写字段前的门禁：禁写字段 / 越域直接抛错（信息里说明原因与可用范围）。"""
    if name in LOCKED_FIELDS:
        raise RuntimeError('字段 %s 禁止写：%s' % (name, LOCKED_FIELDS[name]))
    if name in RANGES:
        lo, hi = RANGES[name]
        if not lo <= int(value) <= hi:
            raise RuntimeError('字段 %s 只能用 %d..%d（实测域），收到 %s' % (name, lo, hi, value))
    return int(value)


def record_state(rec):
    """400 B 记录 → 组件重放用的完整状态快照（39 记录字段 / 13 适性 / 26 能力 / skills / com）。

    这是**从实际字节读出来的最终状态**，用于组件 edit 元数据；用户可写口径请用
    `RECORD_WRITE_KEYS`（36 项）。
    """
    value = int.from_bytes(rec, 'little')
    out = {'fields': {}, 'apt': {}, 'abilities': {}, 'skills': [], 'com': []}
    for key in RECORD_SNAPSHOT_KEYS:
        bit, width, bias = FIELDS[key]
        out['fields'][key] = ((value >> bit) & ((1 << width) - 1)) - bias
    for key, (bit, width) in APT_BITS.items():
        out['apt'][key] = (value >> bit) & ((1 << width) - 1)
    for index, (bit, width, bias) in ABILITY_BITS.items():
        out['abilities'][str(index)] = ((value >> bit) & ((1 << width) - 1)) - bias
    out['skills'] = sorted(name for name, bit in SKILL_BITS.items()
                           if (value >> bit) & 1 and name not in RESERVED_SKILLS)
    out['com'] = sorted(name for name, bit in COM_SKILLS.items() if (value >> bit) & 1)
    return out


def _get(buf, bit, width):
    return (int.from_bytes(buf, 'little') >> bit) & ((1 << width) - 1)


def _set(buf, bit, width, value):
    b = bytearray(buf)
    for k in range(width):
        pos = bit + k
        off = pos // 8
        mask = 1 << (pos % 8)
        if (value >> k) & 1:
            b[off] |= mask
        else:
            b[off] &= ~mask
    return bytes(b)


def read_fields(rec):
    out = {}
    for name, (bit, width, bias) in FIELDS.items():
        out[name] = _get(rec, bit, width) - bias
    out['apt'] = {k: _get(rec, b, w) for k, (b, w) in APT_BITS.items()}
    out['com'] = sorted(k for k, bit in COM_SKILLS.items() if _get(rec, bit, 1))
    return out


def _norm(name):
    return str(name).replace('_', '').lower()


def _skill_remove_from_payload(doc, catalog_name):
    lst = doc.get('_skills')
    if isinstance(lst, list):
        target = _norm(catalog_name)
        doc['_skills'] = [x for x in lst if _norm(x) != target]


def apply_record(rec, edit):
    """edit: {fields, apt, abilities, skills, com, model, remove:{skills,com}, clear:{skills,com}}
    顺序：先 clear → remove → 再 set，避免“先加后被清”。"""
    clear = edit.get('clear') or {}
    if 'skills' in clear:
        for bit in SKILL_BITS.values():
            rec = _set(rec, bit, 1, 0)
    if 'com' in clear:
        for bit in COM_SKILLS.values():
            rec = _set(rec, bit, 1, 0)
    remove = edit.get('remove') or {}
    for name in (remove.get('skills') or []):
        bit = SKILL_BITS_BY_ID[name] if isinstance(name, int) else SKILL_BITS[name.upper()]
        rec = _set(rec, bit, 1, 0)
    for name in (remove.get('com') or []):
        rec = _set(rec, COM_SKILLS[name], 1, 0)
    for name, value in (edit.get('fields') or {}).items():
        bit, width, bias = FIELDS[name]
        rec = _set(rec, bit, width, check_write(name, value) + bias)
    for name, value in (edit.get('apt') or {}).items():
        bit, width = APT_BITS[name]
        rec = _set(rec, bit, width, int(value))
    for name, value in (edit.get('abilities') or {}).items():
        key = name if isinstance(name, int) else int(name)
        bit, width, bias = ABILITY_BITS[key]
        rec = _set(rec, bit, width, int(value) + bias)
    for name in (edit.get('skills') or []):
        if isinstance(name, int):
            bit = SKILL_BITS_BY_ID[name]
        else:
            label = name.upper()
            if label in RESERVED_SKILLS:
                raise ValueError('%s 是预留技能（游戏里显示 dummy），不能设' % label)
            bit = SKILL_BITS[label]
        rec = _set(rec, bit, 1, 1)
    for name in (edit.get('com') or []):
        rec = _set(rec, COM_SKILLS[name], 1, 1)
    return rec


def apply_model(block, model):
    """model: 11 个 0..15 的整数（颈长/颈围/肩高/肩宽/胸围/腰围/手臂/臂长/大腿/小腿/腿长）。"""
    b = bytearray(block)
    for idx, pos in enumerate(MODEL_NIBBLES):
        value = int(model[idx]) & 0xF
        byte = 8 + (pos - 16) // 2
        if (pos - 16) % 2 == 0:
            b[byte] = (b[byte] & 0xF0) | value
        else:
            b[byte] = (b[byte] & 0x0F) | (value << 4)
    return bytes(b)


def apply_payload(doc, edit):
    """同步存档 parameters / 顶层字段；同样按 clear → remove → set 顺序。"""
    arr = None
    for key in ('parameters',):
        val = doc.get(key)
        if isinstance(val, list) and len(val) > 48:
            arr = val
            break
    clear = edit.get('clear') or {}
    remove = edit.get('remove') or {}
    if arr is not None:
        if 'skills' in clear:
            for pidx in set(PARAM_BY_SKILL.values()):
                if pidx < len(arr):
                    arr[pidx] = 0
            doc['_skills'] = []
        for name in (remove.get('skills') or []):
            sid = name if isinstance(name, int) else SKILL_NAMES.index(name.upper())
            pidx = PARAM_BY_SKILL.get(sid)
            if pidx is not None and pidx < len(arr):
                arr[pidx] = 0
            _skill_remove_from_payload(doc, SKILL_NAMES[sid])
    if 'com' in clear:
        doc['ai_playing_styles'] = []
    for name in (remove.get('com') or []):
        cur = doc.get('ai_playing_styles')
        if isinstance(cur, list) and name in cur:
            cur.remove(name)
            doc['ai_playing_styles'] = cur
    if arr is not None:
        for name, value in (edit.get('fields') or {}).items():
            if name in PARAM:
                arr[PARAM[name]] = check_write(name, value)
        for name, value in (edit.get('apt') or {}).items():
            arr[1 + APTITUDES.index(name)] = int(value)
        for name, value in (edit.get('abilities') or {}).items():
            arr[int(name)] = int(value)
        for name in (edit.get('skills') or []):
            sid = (name if isinstance(name, int)
                   else SKILL_NAMES.index(name.upper()))
            pidx = PARAM_BY_SKILL.get(sid)
            if pidx is not None and pidx < len(arr):
                arr[pidx] = 1
    for name, value in (edit.get('fields') or {}).items():
        key = PAYLOAD_KEYS.get(name)
        if key and isinstance(value, int):
            doc[key] = value
    # 技巧：payload 的 _skills 是 camelCase 名单，必须跟着记录位一起补（否则详情页“球员技巧”空）
    add_skills = edit.get('skills') or []
    if add_skills:
        cur = doc.get('_skills')
        cur = list(cur) if isinstance(cur, list) else []
        for name in add_skills:
            sid = (name if isinstance(name, int) else SKILL_NAMES.index(name.upper()))
            label = SKILL_NAMES[sid]
            if all(_norm(x) != _norm(label) for x in cur):
                cur.append(label)
        doc['_skills'] = cur
    # 增能：记录 288..317 三位 + payload initial_booster_id_list 三格
    fedit = edit.get('fields') or {}
    for name in ('booster0', 'booster1', 'booster2'):
        if name in fedit:
            idx = int(name[-1])
            lst = doc.get('initial_booster_id_list')
            lst = list(lst) if isinstance(lst, list) and len(lst) >= 3 else [0, 0, 0]
            lst[idx] = int(fedit[name])
            doc['initial_booster_id_list'] = lst
    # 有球/无球风格：payload 另有 play_style [有球, 无球]，跟着 fields 一起改
    if 'style_in' in fedit or 'style_out' in fedit:
        cur = doc.get('play_style')
        cur = list(cur) if isinstance(cur, list) and len(cur) >= 2 else [0, 0]
        if 'style_in' in fedit:
            cur[0] = int(fedit['style_in'])
        if 'style_out' in fedit:
            cur[1] = int(fedit['style_out'])
        doc['play_style'] = cur
    for name in (edit.get('com') or []):
        cur = doc.get('ai_playing_styles')
        if not isinstance(cur, list):
            cur = []
        if name not in cur:
            cur.append(name)
        doc['ai_playing_styles'] = cur
    return doc
