# -*- coding: utf-8 -*-
"""卡面重绘 · 卡表：存档里有哪些卡、卡种/位置、名字兜底、磁盘缓存（2026-11-29 拆出）。"""
import gzip
import json
import sqlite3

from core import common as redraw_common  # noqa: F401  先设 sys.path / ROOT
from core.common import (CARDS_CACHE, CACHE_VER, COMPONENTS, ROOT, SAVE,
                         TOOL_CARD_EDIT_ONLY, TYPE_SHORT)

from cardrender import layers  # noqa: E402

_NAMES = None

def tool_card_ids():
    """本工具做的卡：`app\\data\\components\\card-*.json` 的 card_id。"""
    out = set()
    folder = COMPONENTS
    try:
        for f in folder.glob('card-*.json'):
            try:
                out.add(str(int(json.loads(f.read_text('utf-8'))['card_id'])))
            except (OSError, ValueError, KeyError, TypeError):
                continue
    except OSError:
        pass
    return out


def _scoped(cards):
    """全局开关：TOOL_CARD_EDIT_ONLY=True 时卡表只保留本工具创建的卡。"""
    if not TOOL_CARD_EDIT_ONLY:
        return cards
    return [c for c in cards if c.get('tool_card')]

def name_table():
    """作者导出的名字表（46,465 条）：key = 14 位卡号 / 低 28 位基础号，value = 名字。

    存档 payload 里 `player_name` 可能缺失（老卡/特殊卡），列表会显示「?」；
    这里按「先 14 位卡号、再低 28 位」兜底（和加卡器 `name_for_card` 同一套规则）。
    """
    global _NAMES
    if _NAMES is None:
        out = {}
        try:
            import gzip
            path = (ROOT / 'runtime' / 'root' / 'outputs' / 'reference'
                    / 'player_editor_names.json.gz')
            for k, v in json.load(gzip.open(path, 'rt', encoding='utf-8')).items():
                if isinstance(v, list):
                    out[str(k)] = next((a for a in reversed(v) if a), '')
                else:
                    out[str(k)] = v or ''
        except (OSError, ValueError):
            pass
        _NAMES = out
    return _NAMES

def name_for_card(cid):
    ed = name_table()
    try:
        cid = int(cid)
    except (TypeError, ValueError):
        return ''
    for key in (str(cid), str(cid & 0xFFFFFFF)):
        if ed.get(key):
            return ed[key]
    return ''

def _cache_sig():
    """缓存指纹：存档（含 -wal）与卡面索引的 mtime+size 变了就重建。"""
    parts = []
    for p in (SAVE, SAVE.with_name(SAVE.name + '-wal'), layers.INDEX):
        try:
            st = p.stat()
            parts.append([str(p), st.st_mtime_ns, st.st_size])
        except OSError:
            parts.append([str(p), 0, 0])
    return {'v': CACHE_VER, 'files': parts}

# ── 「能不能替换卡面」的字段（2026-11-30）──────────────────────────────────
# 事实：`~mods` 压不过 Download\pc9xxx 更新包 → 卡面落在更新包里的卡，出包不生效。
# 判定是**按槽位**的（`_` / `_l` / `f01` / `f09` / `m01`），列表按卡给二态（2026-11-30 用户要求去掉三态）：
#   c['replace']      = '可替换' / '不可替换' / '无索引'
#   c['upd']          = 命中的更新包名（如 'pc9270'；'' = 资源在基础包）
#   c['upd_blocked']  = 被更新包挡住的槽位名列表（空 = 没有挡住的；有值就一定判「不可替换」）
# 这三个字段**不进磁盘缓存**（更新包随游戏更新变化），每次 load_cards 现算。
REPLACE_OK = '可替换'
REPLACE_BLOCKED = '不可替换'
REPLACE_NO_INDEX = '无索引'
REPLACE_CHOICES = ('全部', REPLACE_OK, REPLACE_BLOCKED, REPLACE_NO_INDEX)


def mark_replace(cards):
    """给卡表补上 `replace` / `upd` / `upd_blocked`（就地写；返回同一个 list）。"""
    from core import updates as update_paks
    for card in cards:
        if card.get('no_index'):
            card['replace'], card['upd'], card['upd_blocked'] = REPLACE_NO_INDEX, '', []
            continue
        try:
            rep = update_paks.report(card['id'])
        except Exception:                 # noqa: BLE001  更新包扫描失败：当成能换，别挡住用户
            card['replace'], card['upd'], card['upd_blocked'] = REPLACE_OK, '', []
            continue
        blocked = list(rep.get('blocked') or [])
        card['upd'] = rep.get('pak') or ''
        card['upd_blocked'] = blocked
        card['replace'] = REPLACE_BLOCKED if blocked else REPLACE_OK
    return cards


def load_cards():
    """存档里的卡（只读拷贝），只保留 index 有卡面资源的；默认按 OVR 降序。

    同时带出 `serial` / `acquired_at`，界面上可以切成「入库顺序」。
    入库顺序用 `gameplayers.serial`（原生签人也是递增发号），`acquired_at` 只做同号兜底。

    2026-11-28 加**磁盘缓存** `.tmp\\redraw-cards.json`：指纹（存档/索引 mtime+size）没变就直接
    反序列化，省掉「拷库 + 135 次 json.loads + 46k 名字表」；指纹变了自动重建。

    2026-11-29 v0.8.2 存档读取四条修复（体检见 `ef27-card-face` §8.15）：
      · **存档不存在直接报错**。以前只覆盖「源还在」的文件，存档被移走时会拿 `.tmp` 里上次的
        旧拷贝当存档、静默显示旧卡，指纹还记成 `[路径, 0, 0]` 让缓存一直命中；
      · **拷副本前先删目标三件**（源没有 `-wal`/`-shm` 时不许留上次残留）；
      · **去掉 `immutable=1`**：它让 SQLite 认为文件永不变化、**完全不读 WAL**（实测三件全拷也读不到），
        改用 `mode=ro`（副本可写，WAL 读得动）；
      · **同一 id 多行**（`PRIMARY KEY (id, serial)` 允许）按 `min(serial)` 取，和 `render.card_row()` 一致。
    """
    if not SAVE.is_file():
        raise SystemExit('找不到存档：%s\n游戏目录 data\\gateway 下没有 my-team.sqlite3，'
                         '先确认游戏装在哪、存档没被移走。' % SAVE)
    sig = _cache_sig()
    try:
        cached = json.loads(CARDS_CACHE.read_text('utf-8'))
        if cached.get('sig') == sig and cached.get('cards'):
            return mark_replace(_scoped(cached['cards']))
    except (OSError, ValueError):
        pass
    tmp = ROOT / '.tmp' / 'redraw-ui.sqlite3'
    tmp.parent.mkdir(parents=True, exist_ok=True)
    # 目标先清：源里没有的文件（通常是 -wal/-shm）连副本一起删，别拿上次的残留当新数据
    for suf in ('', '-wal', '-shm'):
        src = SAVE.with_name(SAVE.name + suf)
        dst = tmp.with_name(tmp.name + suf)
        if src.is_file():
            dst.write_bytes(src.read_bytes())
        elif dst.exists():
            dst.unlink()
    con = sqlite3.connect('file:%s?mode=ro' % tmp.as_posix(), uri=True)
    index = layers.load()['cards']
    from cardrender import render as _render             # 卡种/位置筛选要用（模块内 import，避免顶层循环）
    _pos_list = _render.positions()
    out = []
    seen = set()
    tool_ids = tool_card_ids()
    for pid, js, serial, acq in con.execute(
            # order by serial：同 id 多行时取最小 serial（PK 是 (id, serial)，见 render.card_row）
            'select id, json, serial, acquired_at from gameplayers order by serial'):
        cid = str(pid)
        if cid in seen:
            continue
        seen.add(cid)
        try:
            d = json.loads(js)
        except Exception:
            continue
        entry = index.get(cid) or {}
        try:
            serial = int(serial)
        except (TypeError, ValueError):
            serial = 10 ** 9
        no_index = cid not in index
        # 卡种 / 位置：卡种按卡号高位字节（render.TYPE_BY_CODE），位置 = parameters[0] → POSITIONS 下标
        try:
            t_full = _render.card_type(cid)
        except Exception:                 # noqa: BLE001
            t_full = ''
        pos = ''
        params = d.get('parameters') or []
        if params and isinstance(params[0], int) and 0 <= params[0] < len(_pos_list):
            pos = _pos_list[params[0]]
        out.append({'id': cid,
                    'name': (d.get('player_name') or d.get('name')
                             or name_for_card(cid) or '?'),
                    'ovr': d.get('_overall') or '',
                    # 索引里没有的卡（容器里 0 条卡面资源，如 ST 范戴克）也列出来：
                    # 设计码用卡号位域算，槽位面板会写明「有卡无图」
                    'design': entry.get('design') or ('%s 索引缺' % layers.design_of(cid)
                                                      if no_index else '无'),
                    'layers': len(entry.get('layers') or []),
                    'no_index': no_index,
                    # 自制/工坊卡判定（`ef27-add-card` 的定论，2026-11-26 零交叉核过）：
                    # **卡号里的 agent ≥ 4000** = `(id >> 28) & 0xFFF`。池内 catalogue: 全部 <4000、
                    # published-record:（工坊个人球员）全部 ≥4000。本存档 80 自制 / 55 官方，
                    # 与「payload 有 `_personal_player_uuid`」结果完全一致（80/0 交叉）。
                    'custom': (str(cid) in tool_ids
                               or ((int(cid) >> 28) & 0xFFF) >= 4000
                               or 2000 <= ((int(cid) >> 28) & 0xFFF) <= 2100),
                    'tool_card': str(cid) in tool_ids,
                    'type': t_full,
                    'tlabel': TYPE_SHORT.get(t_full, t_full),
                    'position': pos,
                    'serial': serial,
                    'acq': str(acq or '')})
    con.close()
    out.sort(key=lambda c: (-(int(c['ovr']) if str(c['ovr']).isdigit() else 0), c['name']))
    try:
        CARDS_CACHE.parent.mkdir(parents=True, exist_ok=True)
        CARDS_CACHE.write_text(json.dumps({'sig': sig, 'cards': out}, ensure_ascii=False),
                               encoding='utf-8')
    except OSError:
        pass
    return mark_replace(_scoped(out))
