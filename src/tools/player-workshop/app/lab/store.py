# -*- coding: utf-8 -*-
r"""ef27 造卡机（card lab）核心。

把「自制工坊卡」写进游戏实际读取的 live cpk（默认 dt870）并登记存档：

  1. cpk   common/etc/pesdb/Player.bin                插一条 400 B（克隆模板卡，改卡号与名字）
           common/etc/pesdb/PlayerVariationDetail.bin 追加一槽 168 B
  2. 发布  game\cpk -> Download + release 三份同步 + 两处哈希登记（live_publish）
  3. 存档  managed_cards + growth_members + gameplayers（实例/序列号交给加卡器，自带备份）

组件 app\data\components\card-<卡号>.json 只记「意图」（卡号/名字/模板），
作者更新把 dt870 整包换掉后跑 apply 就能重放，不存改好的包。
"""
import bisect
import gzip
import hashlib
import json
import os
import re
import shutil
import socket
import sqlite3
import struct
import sys
import time
import uuid

import textutil

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT_LEVELS = 6
SAVE_REL = os.path.join('data', 'gateway', 'my-team.sqlite3')

# 代码位置：PROJ = player-workshop 工具目录；STUDIO = EF27-Studio（共享底座在 STUDIO/src/shared/base）
CODE_PROJ = os.path.dirname(os.path.dirname(HERE))
CODE_ROOT = os.path.dirname(CODE_PROJ)
STUDIO = (CODE_PROJ if os.path.isdir(os.path.join(CODE_PROJ, 'src', 'shared', 'base'))
          else os.path.dirname(os.path.dirname(CODE_ROOT)))
SIM_BASE = os.path.normcase(os.path.realpath(os.path.join(CODE_PROJ, 'cache', 'simulation')))
SIMULATION = (os.environ.get('EF27_CARD_LAB_SIMULATION') or '').strip() == '1'
OVERRIDE_ENVS = ('EF27_WORKSHOP_PROJ', 'EF27_CARD_LAB_COMPONENTS',
                 'EF27_CARD_LAB_STATE', 'EF27_CARD_LAB_BACKUPS')
SIM_RUN = None                      # 由 _guard_layout() 填：cache\simulation\<本次运行>
ISOLATION = {'simulation': SIMULATION, 'sim_base': SIM_BASE, 'sim_run': None}


def _norm_path(path):
    """规范化绝对路径：abspath + realpath（解析 symlink/junction）+ normcase。"""
    return os.path.normcase(os.path.realpath(os.path.abspath(str(path))))


def _inside(path, base):
    """path 是否在 base 之内（两者都先规范化；跨盘返回 False）。"""
    try:
        return os.path.commonpath([_norm_path(path), _norm_path(base)]) == _norm_path(base)
    except ValueError:
        return False


def _assert_sim_path(path, label='write'):
    """模拟模式：任何写目标必须落在本次隔离根内，否则直接抛错（不降级）。"""
    if not SIMULATION:
        return
    if not _inside(path, SIM_RUN):
        raise RuntimeError('模拟模式拒绝写隔离根之外（%s）：%s（隔离根 %s）'
                           % (label, path, SIM_RUN))

PESDB = 'common/etc/pesdb/'
PLAYER = PESDB + 'Player.bin'
VD = PESDB + 'PlayerVariationDetail.bin'
APPEARANCE = 'common/etc/appearance/PlayerAppearance.bin'
PLAYER_REC = 400
VD_SLOT = 56          # 一条记录的 56 B：+0 u64 卡号、+8 u32 标志、+12..56 设计名（44 B ASCII）
# 2026-12-13 实测：游戏按 **168 B 一条** 读这张表（= 3 × 56），第 1 格才是「卡号 + 设计名」，
# 第 2 格常放设计/系列 id（51/52/53/54、28526、842147616…，无名字），第 3 格恒 0。
# 证据：基线 2,440,872 B = 168 × 14,529 整；14,483 条带名字的槽 **100%** 落在 168 的整数倍上；
# 本工具 12-13 改成 56 B 追加后，文件变 168×14,532 + 112（残尾 2 格 = 追加过的卡被删后的洞）。
VD_GROUP = 168
APP_REC = 64
NAME_FIELDS = ((88, 61, False), (149, 61, True), (210, 61, False), (271, 61, True), (332, 68, False))

DEFAULT_LIVE = 'dt870_console_win.cpk'
DEFAULT_TEMPLATE = 89055610058935          # Kane，工坊卡（agent 4078 / 设计 0500）
GATEWAY_PORT = 8086
FMT = 'ef27-card-component-v1'
# 本工坊自编 agent 号段（2026-12-13 用户定）：只允许 2000..2100，
# 不再和吹雪工坊 / 官方已用号段（>=4000）混在一起；取号前先探测占用。
AGENT_LO, AGENT_HI = 2000, 2100
AGENT_RANGE = (AGENT_LO, AGENT_HI)


# ---------------------------------------------------------------- 定位游戏根

def _looks_like_root(path):
    """以存档为唯一判据（跟教练修改器 / 加卡器一致）。"""
    try:
        return os.path.isfile(os.path.join(path, SAVE_REL))
    except OSError:
        return False


def _find_root(start):
    d = os.path.abspath(start)
    for _ in range(ROOT_LEVELS + 1):
        if _looks_like_root(d):
            return d
        parent = os.path.dirname(d)
        if parent == d:
            break
        d = parent
    return None


def pick_root():
    if SIMULATION:
        # 模拟模式：必须显式给出 EF27_CARD_LAB_ROOT，且必须落在 cache\simulation 下。
        raw = (os.environ.get('EF27_CARD_LAB_ROOT') or '').strip().strip('"')
        if not raw:
            raise RuntimeError('模拟模式必须显式设置 EF27_CARD_LAB_ROOT 指向隔离根；已拒绝启动')
        if not _looks_like_root(raw):
            raise RuntimeError('模拟模式 EF27_CARD_LAB_ROOT 不是有效游戏根（缺存档）：%s' % raw)
        path = os.path.abspath(raw)
        if not _inside(path, SIM_BASE):
            raise RuntimeError('模拟 root 不在隔离目录 %s 下：%s；已拒绝启动' % (SIM_BASE, path))
        return path
    for env_name in ('EF27_CARD_LAB_ROOT', 'EF27_GAME_ROOT'):
        env = os.environ.get(env_name, '').strip().strip('"')
        if env and _looks_like_root(env):
            return os.path.abspath(env)
    for base in (HERE, os.path.dirname(HERE), CODE_PROJ):
        hint = os.path.join(base, 'root-path.txt')
        try:
            with open(hint, encoding='utf-8', errors='ignore') as fh:
                raw = fh.read().strip().strip('"')
        except OSError:
            continue
        if raw and _looks_like_root(raw):
            return os.path.abspath(raw)
    found = _find_root(HERE)
    if found:
        return found
    raise RuntimeError(
        '找不到游戏根目录（需要 data\\gateway\\my-team.sqlite3）。\n'
        '  · 在 player-workshop\\app\\root-path.txt 写入游戏根目录；或\n'
        '  · 设置环境变量 EF27_CARD_LAB_ROOT=<游戏根目录>；或\n'
        '  · 在工具目录写一个 root-path.txt（一行，写游戏根目录）。')


ROOT = pick_root()
# 决策 5：外部残留的 live 路径一律不许沿用——强制统一到本次 ROOT。
os.environ['EF27_GAME_ROOT'] = ROOT
os.environ['EF27_ADD_CARD_ROOT'] = ROOT
for _p in (os.path.join(ROOT, 'runtime'),
           os.path.join(STUDIO, 'src', 'shared', 'base', 'libs')):
    if os.path.isdir(_p) and _p not in sys.path:
        sys.path.insert(0, _p)

import save_backup  # noqa: E402


def _env_path(name):
    """读取路径覆盖变量：只有模拟模式允许，且必须在本轮隔离根内。"""
    raw = (os.environ.get(name) or '').strip().strip('"')
    if not raw:
        return None
    if not SIMULATION:
        raise RuntimeError('%s 只允许在隔离模拟模式（EF27_CARD_LAB_SIMULATION=1）使用；'
                           '当前是 live 模式，已拒绝启动（防止误写正式目录）。' % name)
    if not _inside(raw, SIM_RUN):
        raise RuntimeError('%s=%s 不在本轮隔离根 %s 下；已拒绝启动'
                           % (name, raw, SIM_RUN))
    return os.path.abspath(raw)


if SIMULATION:
    # 本轮隔离根 = cache\simulation\<运行名>（root/components/backups/state 的共同父目录）
    _rel = os.path.relpath(_norm_path(ROOT), SIM_BASE)
    _first = _rel.split(os.sep)[0]
    if _first in ('', '.', '..'):
        raise RuntimeError('模拟 root 无法确定本轮隔离根：%s' % ROOT)
    SIM_RUN = os.path.join(SIM_BASE, _first)
    ISOLATION['sim_run'] = SIM_RUN

PROJ = _env_path('EF27_WORKSHOP_PROJ') or CODE_PROJ
COMPONENTS_DIR = _env_path('EF27_CARD_LAB_COMPONENTS') or os.path.join(PROJ, 'app', 'data', 'components')
STATE_DIR = _env_path('EF27_CARD_LAB_STATE') or os.path.join(PROJ, 'app', 'data', 'lab')
STATE = os.path.join(STATE_DIR, 'state.json')
BACKUP_DIR = _env_path('EF27_CARD_LAB_BACKUPS') or os.path.join(PROJ, 'cache', 'backups')
INSTALLED = os.path.join(ROOT, 'data', 'gateway', 'pc-installed.json')
SAVE = os.path.join(ROOT, SAVE_REL)


def _guard_layout():
    """模拟模式：root/save/components/state/backups/installed/proj 必须同属本轮隔离根。"""
    if not SIMULATION:
        return
    checks = (('ROOT', ROOT), ('SAVE', SAVE), ('INSTALLED', INSTALLED),
              ('COMPONENTS', COMPONENTS_DIR), ('STATE', STATE),
              ('BACKUPS', BACKUP_DIR), ('PROJ', PROJ))
    for label, path in checks:
        if not _inside(path, SIM_RUN):
            raise RuntimeError('模拟隔离校验失败：%s=%s 不在本轮隔离根 %s 下'
                               % (label, path, SIM_RUN))
    if _inside(ROOT, os.path.join(CODE_ROOT, 'game')) \
            or _inside(ROOT, os.path.join(CODE_ROOT, 'data')):
        raise RuntimeError('模拟 root 指向了 live 游戏数据：%s' % ROOT)
    ISOLATION.update({'root': ROOT, 'save': SAVE, 'components': COMPONENTS_DIR,
                      'state': STATE, 'backups': BACKUP_DIR,
                      'installed': INSTALLED, 'project': PROJ})


_guard_layout()


# ---------------------------------------------------------------- 基础工具

def sha256(data):
    if isinstance(data, str):
        h = hashlib.sha256()
        with open(data, 'rb') as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b''):
                h.update(chunk)
        return h.hexdigest()
    return hashlib.sha256(data).hexdigest()


def _nc():
    import native_cpk
    return native_cpk


def _lp():
    import live_publish
    if SIMULATION:
        _assert_module_root(live_publish, 'live_publish')
    return live_publish


def _sk():
    import savekit
    if SIMULATION:
        _assert_module_root(savekit, 'savekit')
    return savekit


def _assert_module_root(module, label):
    """模拟模式：被复用的 base 库必须和 store 指向同一个（模拟）ROOT。"""
    got = getattr(module, 'ROOT', None)
    if got is None or _norm_path(got) != _norm_path(ROOT):
        raise RuntimeError('%s.ROOT=%s 不是模拟 root %s，拒绝继续' % (label, got, ROOT))


def _read_json(path, default=None):
    try:
        with open(path, encoding='utf-8') as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return default


def _write_json(path, doc):
    _assert_sim_path(path, 'json')
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8', newline='\n') as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=2)
        fh.write('\n')
    os.replace(tmp, path)


def _win_process_running(exe='eFootball.exe'):
    if os.name != 'nt':
        return False
    try:
        import ctypes
        from ctypes import wintypes

        class PROCESSENTRY32(ctypes.Structure):
            _fields_ = [
                ('dwSize', wintypes.DWORD), ('cntUsage', wintypes.DWORD),
                ('th32ProcessID', wintypes.DWORD),
                ('th32DefaultHeapID', ctypes.POINTER(ctypes.c_ulong)),
                ('th32ModuleID', wintypes.DWORD), ('cntThreads', wintypes.DWORD),
                ('th32ParentProcessID', wintypes.DWORD),
                ('pcPriClassBase', ctypes.c_long), ('dwFlags', wintypes.DWORD),
                ('szExeFile', ctypes.c_char * 260),
            ]

        k32 = ctypes.windll.kernel32
        snap = k32.CreateToolhelp32Snapshot(0x2, 0)
        if snap in (0, -1):
            return False
        try:
            entry = PROCESSENTRY32()
            entry.dwSize = ctypes.sizeof(PROCESSENTRY32)
            ok = k32.Process32First(snap, ctypes.byref(entry))
            while ok:
                if entry.szExeFile.decode('mbcs', 'replace').lower() == exe.lower():
                    return True
                ok = k32.Process32Next(snap, ctypes.byref(entry))
            return False
        finally:
            k32.CloseHandle(snap)
    except Exception:  # noqa: BLE001
        return False


def game_running():
    # 隔离模拟测试：显式 config 下不读真实 8086/进程，避免把测试写回 live。
    if os.environ.get('EF27_CARD_LAB_SIMULATION') == '1':
        return False
    try:
        with socket.create_connection(('127.0.0.1', GATEWAY_PORT), 0.3):
            return True
    except OSError:
        pass
    return _win_process_running()


# ---------------------------------------------------------------- live 包

def release_dir():
    rel = ''
    doc = _read_json(INSTALLED, {}) or {}
    rel = doc.get('release') or ''
    cands = []
    if rel:
        p = os.path.join(ROOT, rel.replace('\\', os.sep))
        cands.append(p)
        # V3 的 release 目录可能没有 dt870 副本（只有 manifest/players.json）；
        # 登记里指向的目录存在就先认它，不再强制要求 dt870 文件。
        if os.path.isdir(p):
            return p
    base = os.path.join(ROOT, 'data', 'studio', 'pc-native', 'releases')
    if os.path.isdir(base):
        cands += [os.path.join(base, n) for n in sorted(os.listdir(base), reverse=True)]
    for d in cands:
        if os.path.isdir(d) and os.path.isfile(os.path.join(d, DEFAULT_LIVE)):
            return d
    for d in cands:
        if os.path.isdir(d):
            return d
    raise RuntimeError('找不到当前 release 目录（data\\studio\\pc-native\\releases）')


def live_cpk_name():
    try:
        with open(os.path.join(release_dir(), 'manifest.json'), 'rb') as fh:
            head = fh.read(256 * 1024)
    except OSError:
        return DEFAULT_LIVE
    m = re.search(rb'"live_cpk"\s*:\s*"([^"]+)"', head)
    return m.group(1).decode('utf-8') if m else DEFAULT_LIVE


def live_path(name=None):
    return os.path.join(ROOT, 'game', 'cpk', name or live_cpk_name())


def recorded_sha():
    return (_read_json(INSTALLED, {}) or {}).get('live_cpk_sha256')


def copies(name=None):
    name = name or live_cpk_name()
    out = {
        'game': os.path.join(ROOT, 'game', 'cpk', name),
        'download': os.path.join(ROOT, 'game', 'ProgramData', 'KONAMI', 'eFootball', 'ST',
                                 'Download', name),
        'release': os.path.join(release_dir(), name),
    }
    return {k: (sha256(p) if os.path.isfile(p) else '') for k, p in out.items()}


# ---------------------------------------------------------------- 组件

def component_path(card_id):
    return os.path.join(COMPONENTS_DIR, 'card-%d.json' % int(card_id))


def load_components():
    comps = []
    if not os.path.isdir(COMPONENTS_DIR):
        return comps
    for name in sorted(os.listdir(COMPONENTS_DIR)):
        if not name.endswith('.json') or name.startswith('.'):
            continue
        path = os.path.join(COMPONENTS_DIR, name)
        doc = _read_json(path)
        if not doc or doc.get('format') != FMT:
            raise RuntimeError('%s：组件格式不认识（%s）' % (name, (doc or {}).get('format')))
        if not doc.get('card_id'):
            raise RuntimeError('%s：缺少 card_id' % name)
        doc['_file'] = name
        comps.append(doc)
    comps.sort(key=lambda d: int(d['card_id']))
    return comps


def write_component(doc):
    doc = dict(doc)
    doc.setdefault('format', FMT)
    doc.setdefault('version', 1)
    doc.setdefault('enabled', True)
    path = component_path(doc['card_id'])
    _write_json(path, doc)
    return path


def delete_component(card_id):
    path = component_path(card_id)
    if os.path.isfile(path):
        os.remove(path)
        return True
    return False


# ---------------------------------------------------------------- 表结构

def player_ids(raw):
    if len(raw) % PLAYER_REC:
        raise RuntimeError('Player.bin 长度不是 400 的整数倍：%d' % len(raw))
    return [struct.unpack_from('<Q', raw, i * PLAYER_REC + 8)[0]
            for i in range(len(raw) // PLAYER_REC)]


def vd_ids(raw):
    """VD 槽表：56 B/槽、从 0 起算；文件尾部允许 <56 的填充字节（实测 4 B）。"""
    return [struct.unpack_from('<Q', raw, i * VD_SLOT)[0]
            for i in range(len(raw) // VD_SLOT)]


def record_names(rec):
    """Player.bin 里成对存的名字段：第一个是全名、第二个是短名。"""
    segs = []
    j = 88
    while j < len(rec):
        while j < len(rec) and rec[j] == 0:
            j += 1
        start = j
        while j < len(rec) and rec[j] != 0:
            j += 1
        if j > start:
            segs.append(rec[start:j].decode('ascii', 'replace'))
    return segs


def build_record(template_rec, card_id, name, short):
    rec = bytearray(template_rec)
    struct.pack_into('<Q', rec, 8, int(card_id))
    name = textutil.ascii_name(name, 'PLAYER%d' % int(card_id))
    short = textutil.ascii_short(short or name, 'PLAYER%d' % int(card_id))
    for off, width, is_short in NAME_FIELDS:
        text = (short if is_short else name).encode('ascii', 'replace')[:width - 1]
        rec[off:off + width] = text + b'\x00' * (width - len(text))
    return bytes(rec)


def _insert_player(raw, template_id, card_id, name, short, record=None):
    """插一条 400 B 记录；`record` 给了就直接用（自带模板，不依赖 cpk 里的模板卡）。"""
    ids = player_ids(raw)
    if card_id in ids:
        return raw, False
    if record is None:
        if template_id not in ids:
            raise RuntimeError('模板卡 %d 不在 Player.bin 里（作者更新后换一张模板）' % template_id)
        t = ids.index(template_id)
        record = raw[t * PLAYER_REC:(t + 1) * PLAYER_REC]
    rec = build_record(record, card_id, name, short)
    pos = bisect.bisect_left(ids, card_id)
    return raw[:pos * PLAYER_REC] + rec + raw[pos * PLAYER_REC:], True


def _insert_vd(raw, template_id, card_id, slot=None, name=None):
    """插一条 **168 B 记录**（3 × 56）到表尾，按 168 对齐。

    历史教训（2026-12-13）：改成「56 B 单条追加」后，新记录落进某条记录的第 2/3 格，
    游戏按 168 B 一条读 → 看不到这条卡号，设计名（类型文字）就不显示。
    `slot` 仍是 56 B（模板包 / 自带模板里存的 VD 槽）；给了就整格覆盖第 1 格，
    其余两格沿用模板那条记录（第 2 格常是设计/系列 id，别清零）。
    """
    ids = vd_ids(raw)
    if card_id in ids:
        return raw, False
    whole = (len(raw) // VD_GROUP) * VD_GROUP
    if len(raw) != whole:
        if raw[whole:].strip(b'\x00'):        # 残尾不是空的 → 不敢动，报错让人看
            raise RuntimeError('PlayerVariationDetail.bin 不是 168 的整数倍，残尾还有数据（%d B）：'
                               '先跑 verify 看 VD 体检，再手动处理' % (len(raw) - whole))
        raw = raw[:whole]                     # 历史 56 B 追加留下的空残尾，切掉
        ids = vd_ids(raw)
    if template_id in ids:
        t = ids.index(template_id) // 3
        rec = bytearray(raw[t * VD_GROUP:(t + 1) * VD_GROUP])
    elif slot is not None:
        rec = bytearray(VD_GROUP)
    else:
        raise RuntimeError('模板卡 %d 不在 PlayerVariationDetail.bin 里' % template_id)
    if slot is not None:
        rec[0:VD_SLOT] = bytes(slot)           # 自带模板/零基线的 56 B 槽
    if name:
        text = str(name)[:43].encode('ascii', 'replace')
        rec[12:56] = text + b'\x00' * (44 - len(text))
    struct.pack_into('<Q', rec, 0, int(card_id))
    return raw + bytes(rec), True


def _drop_player(raw, card_id):
    ids = player_ids(raw)
    if card_id not in ids:
        return raw, False
    i = ids.index(card_id)
    return raw[:i * PLAYER_REC] + raw[(i + 1) * PLAYER_REC:], True


def _drop_vd(raw, card_id):
    """把整条 168 B 记录清零（不搬动别的记录，保持 168 对齐）。"""
    ids = vd_ids(raw)
    if card_id not in ids:
        return raw, False
    at = (ids.index(card_id) // 3) * VD_GROUP
    end = min(at + VD_GROUP, len(raw))
    return raw[:at] + bytes(end - at) + raw[end:], True


# ---------------------------------------------------------------- conv 表（动效/资源名换算）
#
# `common/etc/playercard/filenameConvTable.csv`：BOM + 9,900 行 CRLF，两列 `before,after`。
# 游戏按 `<设计>_<期次|agent>_<槽>` 查这张表拿“实际资源名”（工坊卡是一个哈希）。
# 自编 agent 要出 f02 动效，必须补 `<设计>_<agent>_f02` 与 `_f02_v` 两行（值指向已有影片）。

CONV = 'common/etc/playercard/filenameConvTable.csv'


def conv_rows(raw):
    """[(before, after)]；跳过 BOM、表头与空行。"""
    out = []
    for line in raw.decode('utf-8-sig').splitlines():
        if not line.strip() or ',' not in line:
            continue
        before, after = line.split(',', 1)
        if before == 'before':
            continue
        out.append((before.strip(), after.strip()))
    return out


def conv_find(raw, key):
    for before, after in conv_rows(raw):
        if before == key:
            return after
    return None


def conv_edit(raw, add=None, remove=None):
    """增/删 conv 行；保留 BOM + CRLF，新行追加在末尾。返回 (新字节, 变更描述列表)。"""
    pairs = conv_rows(raw)
    index = {b: i for i, (b, _) in enumerate(pairs)}
    changed = []
    for key in (remove or []):
        if key in index:
            pairs[index[key]] = (key, None)
            changed.append('conv -%s' % key)
    for key, value in (add or {}).items():
        old = pairs[index[key]][1] if key in index else None
        if key in index:
            pairs[index[key]] = (key, value)
        else:
            index[key] = len(pairs)
            pairs.append((key, value))
        if old is None:
            changed.append('conv +%s → %s' % (key, value))
        elif old != value:
            changed.append('conv %s：%s → %s' % (key, old, value))
    body = '\r\n'.join('%s,%s' % (b, a) for b, a in pairs if a is not None)
    return b'\xef\xbb\xbf' + body.encode('utf-8') + b'\r\n', changed


def conv_agent_keys(design, agent):
    """某个「设计 + agent」该有的两行动效映射键（先后顺序固定）。"""
    head = '%s_%d' % (design, int(agent))
    return '%s_f02' % head, '%s_f02_v' % head


def conv_apply(add=None, remove=None, dry_run=False):
    """只改 conv 表：备份 cpk → 写 → 发布（不动三张表）。"""
    if game_running():
        raise RuntimeError('游戏或网关仍在运行，请先完全退出')
    path = live_path()
    c = read_cpk(path)
    raw = _nc().unwrap(c.read(CONV))
    new, changes = conv_edit(raw, add=add, remove=remove)
    if not changes:
        return {'status': 'up-to-date', 'changes': []}
    out = _repack(c, {CONV: new})
    if dry_run:
        return {'status': 'dry-run', 'changes': changes,
                'previous': sha256(path), 'target': hashlib.sha256(out).hexdigest()}
    stamp = _op_stamp()
    bak = _backup_cpk(path, stamp, op='conv')
    _write_cpk(path, out)
    res = publish(os.path.basename(path))
    _save_state(res.get('new'))
    pruned = _maybe_prune()
    return {'status': 'applied', 'changes': changes, 'backup': bak, 'backup_stamp': stamp,
            'sha256': res.get('new'), 'pruned': pruned}


# ---------------------------------------------------------------- agent 号分配

AGENT_REG = os.path.join(STATE_DIR, 'agents.json')


def _agents_from_conv(raw):
    """从 conv 表键里抠出 agent（`<设计>_<agent>_<槽>`；不是这个形状的忽略）。"""
    out = set()
    for before, _ in conv_rows(raw):
        parts = before.split('_')
        if len(parts) >= 3 and parts[1].isdigit() and int(parts[1]) >= 1000:
            out.add(int(parts[1]))
    return out


def agent_usage(cpk=None):
    """agent 占用：{'cards': {agent: 张数}, 'conv': set, 'ours': {agent: 卡号}}。

    cards 覆盖官方卡 + 工坊卡 + 吹雪卡（只要装进了 cpk 就算占用）。
    """
    c = cpk or read_cpk()
    ids = player_ids(_nc().unwrap(c.read(PLAYER)))
    cards = {}
    for cid in ids:
        agent = (cid >> 28) & 0xFFF
        cards[agent] = cards.get(agent, 0) + 1
    try:
        conv = _agents_from_conv(_nc().unwrap(c.read(CONV)))
    except (KeyError, RuntimeError):
        conv = set()
    ours = {}
    for comp in load_components():
        try:
            ours[int(comp.get('agent') or 0)] = int(comp['card_id'])
        except (TypeError, ValueError, KeyError):
            continue
    return {'cards': cards, 'conv': conv, 'ours': ours}


def free_agents(lo=AGENT_LO, hi=AGENT_HI, usage=None):
    """没被任何卡/conv 占用的 agent（给了 usage 就复用，省一次读包）。"""
    usage = usage or agent_usage()
    used = set(usage['cards']) | set(usage['conv']) | set(usage['ours'])
    reg = _read_json(AGENT_REG, {}) or {}
    used |= {int(k) for k in reg if str(k).isdigit()}
    return [a for a in range(lo, hi + 1) if a not in used]


def pick_agent(lo=AGENT_LO, hi=AGENT_HI, exclude=None, usage=None):
    """取最小的空闲 agent；`exclude` 里的是本次要一起占用的号。"""
    skip = set(exclude or ())
    for a in free_agents(lo, hi, usage):
        if a not in skip:
            return a
    raise RuntimeError('%d..%d 没有空闲 agent 了' % (lo, hi))


def reserve_agent(agent, card_id):
    """把 agent 记进本地登记表（删卡后也不复用）。"""
    reg = _read_json(AGENT_REG, {}) or {}
    reg[str(int(agent))] = {'card_id': int(card_id), 'at': time.strftime('%Y-%m-%dT%H:%M:%S')}
    _write_json(AGENT_REG, reg)


def release_agent(agent):
    reg = _read_json(AGENT_REG, {}) or {}
    if reg.pop(str(int(agent)), None) is not None:
        _write_json(AGENT_REG, reg)


# ---------------------------------------------------------------- 外观表（与 Player.bin 逐条并行）

def app_header(card_id):
    """外观表块头：(卡号低 32 位, (设计 << 8) | (agent >> 4))。"""
    info = split_id(card_id)
    return ((int(card_id) & 0xFFFFFFFF),
            ((info['style'] & 0xFF) << 8) | ((info['agent'] >> 4) & 0xFF))


def appearance_blocks(raw):
    return [raw[i:i + APP_REC] for i in range(0, len(raw), APP_REC)]


def appearance_layout(ids, raw):
    """按 Player 顺序给外观块建立索引映射。

    V3 dt870 在第 33,349 块处多了一个孤儿块（word0=0xf02e21a0），
    直接拿 Player 下标读外观会从那里开始错位。这里跳过不匹配的孤儿块，
    保留原块顺序；返回 (mapping, orphans, blocks)。
    mapping[i] = 第 i 个 Player 对应的外观块下标（找不到为 None）。
    orphans 记录每个孤立块的原始下标、所在的 Player 间隙和头部两字。
    """
    blocks = appearance_blocks(raw)
    mapping = []
    orphans = []
    j = 0
    for i, cid in enumerate(ids):
        want = int(cid) & 0xFFFFFFFF
        while j < len(blocks) and struct.unpack_from('<I', blocks[j], 0)[0] != want:
            orphans.append({'index': j, 'gap': i,
                            'word0': struct.unpack_from('<I', blocks[j], 0)[0],
                            'word1': struct.unpack_from('<I', blocks[j], 4)[0]})
            j += 1
        if j < len(blocks):
            mapping.append(j)
            j += 1
        else:
            mapping.append(None)
    while j < len(blocks):
        orphans.append({'index': j, 'gap': len(ids),
                        'word0': struct.unpack_from('<I', blocks[j], 0)[0],
                        'word1': struct.unpack_from('<I', blocks[j], 4)[0]})
        j += 1
    return mapping, orphans, blocks


def appearance_index_of(card_id, ids=None, raw=None):
    if ids is None or raw is None:
        c = read_cpk()
        nc = _nc()
        if ids is None:
            ids = player_ids(nc.unwrap(c.read(PLAYER)))
        if raw is None:
            raw = nc.unwrap(c.read(APPEARANCE))
    try:
        i = ids.index(int(card_id))
    except ValueError:
        return None
    mapping, _orphans, _blocks = appearance_layout(ids, raw)
    return mapping[i]


def _app_make_block(src, card_id):
    block = bytearray(src if len(src) == APP_REC else bytes(APP_REC))
    word0, word1 = app_header(card_id)
    struct.pack_into('<I', block, 0, word0)
    struct.pack_into('<I', block, 4, word1)
    return bytes(block)


def appearance_block_of(card_id, ids=None, raw=None):
    """按 **Player.bin 的索引**取某张卡的外观块（P1-6）。

    为什么不能按 `word0` 找：外观块头 `+0` 只有卡号低 32 位 = `((agent & 0xF) << 28) | person`，
    agent 相差 16 的倍数（4001 与 4017）会得到**同一个 word0**，于是"借用外观"可能借到另一张卡。
    这里改成和 Player.bin 完全一样的位置索引，来源卡和目标卡一一对应。
    """
    if ids is None or raw is None:
        c = read_cpk()
        nc = _nc()
        if ids is None:
            ids = player_ids(nc.unwrap(c.read(PLAYER)))
        if raw is None:
            raw = nc.unwrap(c.read(APPEARANCE))
    mapping, _orphans, _blocks = appearance_layout(ids, raw)
    try:
        index = ids.index(int(card_id))
    except ValueError:
        return bytes(APP_REC)
    ai = mapping[index]
    if ai is None:
        return bytes(APP_REC)
    at = ai * APP_REC
    return raw[at:at + APP_REC]


def _app_source_block(raw, template, ids=None):
    """兼容旧签名：给了 ids 就按索引取；没给就现读一次 cpk（**不再用 word0 猜**）。"""
    return appearance_block_of(template, ids=ids, raw=raw)


def insert_appearance(raw, pos, template, card_id, block=None, ids=None):
    """在 pos 处插一块外观（参数取自模板卡 / 自带模板字节）；与 Player.bin 插入位置一一对应。"""
    if ids is None:
        c = read_cpk()
        ids = player_ids(_nc().unwrap(c.read(PLAYER)))
    _mapping, orphans, _blocks = appearance_layout(ids, raw)
    src = block if block is not None else _app_source_block(raw, template, ids=ids)
    blk = _app_make_block(src, card_id)
    at_index = pos + sum(1 for o in orphans if o['gap'] <= pos)
    at = at_index * APP_REC
    return raw[:at] + blk + raw[at:]


def drop_appearance(raw, index, ids=None):
    if ids is None:
        c = read_cpk()
        ids = player_ids(_nc().unwrap(c.read(PLAYER)))
    mapping, _orphans, _blocks = appearance_layout(ids, raw)
    ai = mapping[index] if 0 <= index < len(mapping) else None
    at = (ai if ai is not None else index) * APP_REC
    return raw[:at] + raw[at + APP_REC:]


def appearance_check(ids, raw):
    """(块数, 按位置对齐数)。正常：块数 == len(ids) 且全对齐。"""
    mapping, _orphans, blocks = appearance_layout(ids, raw)
    return len(blocks), sum(1 for x in mapping if x is not None)


def vd_check(raw):
    """VD 对齐体检：(整记录数, 残尾字节, 名字不在记录首格的条数, 名字总数)。

    正常：残尾 0、错位 0。错位非 0 = 有记录被 56 B 追加打过散（2026-12-13 的返工点）。
    """
    whole = (len(raw) // VD_GROUP) * VD_GROUP
    bad = 0
    named = 0
    for i in range(len(raw) // VD_SLOT):
        at = i * VD_SLOT
        if not raw[at + 12:at + 56].strip(b'\x00'):
            continue
        named += 1
        if i % 3:
            bad += 1
    return whole // VD_GROUP, len(raw) - whole, bad, named


def repair_appearance(dry_run=False):
    """按 word0 多重集把外观表重排成 Player.bin 的顺序；dry_run 只统计。"""
    if game_running():
        raise RuntimeError('游戏或网关仍在运行，请先完全退出')
    path = live_path()
    c = read_cpk(path)
    praw = _nc().unwrap(c.read(PLAYER))
    ids = player_ids(praw)
    araw = _nc().unwrap(c.read(APPEARANCE))
    _mapping, orphans, blocks = appearance_layout(ids, araw)
    aligned = sum(1 for x in _mapping if x is not None)
    if aligned == len(ids):
        before = (len(blocks), aligned)
        return {'status': 'dry-run' if dry_run else 'up-to-date', 'records': len(ids),
                'before': before, 'after': before, 'missing': 0, 'extra': len(orphans),
                'orphans': len(orphans), 'previous': sha256(araw), 'target': sha256(araw)}
    by_word = {}
    for block in blocks:
        by_word.setdefault(struct.unpack_from('<I', block, 0)[0], []).append(block)
    before = (len(blocks), aligned)
    out_blocks, missing = [], 0
    for cid in ids:
        pool = by_word.get(cid & 0xFFFFFFFF)
        if pool:
            out_blocks.append(pool.pop(0))
        else:
            out_blocks.append(bytes(APP_REC))
            missing += 1
    new_raw = b''.join(out_blocks)
    after = appearance_check(ids, new_raw)
    res = {'records': len(ids), 'before': before, 'after': after, 'missing': missing,
           'extra': sum(len(v) for v in by_word.values()),
           'previous': sha256(araw), 'target': sha256(new_raw)}
    if dry_run or after == (len(ids), len(ids)):
        res['status'] = 'dry-run' if dry_run else 'up-to-date'
        return res
    stamp = _op_stamp()
    bak = _backup_cpk(path, stamp, op='appearance')
    out = _repack(c, {APPEARANCE: new_raw})
    _write_cpk(path, out)
    published = publish(os.path.basename(path))
    _save_state(published.get('new'))
    res.update(status='applied', backup=bak, backup_stamp=stamp,
               sha256=published.get('new'))
    return res



# ---------------------------------------------------------------- 读 / 写 cpk

def read_cpk(path=None):
    path = path or live_path()
    with open(path, 'rb') as fh:
        return _nc().Cpk(fh.read())


def _wrap_checked(nc, plain, orig, label):
    blob = nc.wrap(plain, orig)
    if nc.unwrap(blob) != plain:
        raise RuntimeError('%s：wrap/unwrap 往返不一致，放弃' % label)
    return blob


def _repack(c, changes):
    """changes: {表名: 新明文}；返回整包新字节并做逐条自检。"""
    nc = _nc()
    replaced = {}
    for name, plain in changes.items():
        replaced[name] = _wrap_checked(nc, plain, c.read(name), name)
    out = c.replace(replaced)
    c2 = nc.Cpk(out)
    diff = [k for k in c.files if c.read(k) != c2.read(k)]
    # V3 的 cpk `files` 是路径哈希名（V2 是逻辑路径）；按 cpk 实际存储名比对。
    expected = set(replaced)
    if getattr(c, 'hashed', False) and hasattr(nc, 'hashed_name'):
        expected = {nc.hashed_name(k) for k in replaced}
    if set(diff) != expected:
        raise RuntimeError('自检失败：改动的条目 %r != 预期 %r' % (diff, sorted(expected)))
    # 再按逻辑路径复核一遍改动条目（c2.read 走逻辑名可在 V2/V3 通用）。
    for name, blob in replaced.items():
        if c2.read(name) != blob:
            raise RuntimeError('自检失败：%s 不是预期内容' % name)
    return out


# ---------------------------------------------------------------- 备份 / 配对 / 轮转 / 回滚
#
# 一次写操作 = 一份 cpk 备份 + 一份存档备份，**同一枚时间戳**（`_op_stamp()`），
# 所以「回滚」能精确回到某次操作之前。老备份（2026-12-11 之前生成的）没有同戳，
# 按「cpk 备份在前、存档备份在后 3 分钟内」近似配对，配对结果标 `approx`。

BACKUP_INDEX = os.path.join(BACKUP_DIR, 'index.json')
_SAVE_BACKUP_POLICY = save_backup.policy()
BASELINE_KEEP = _SAVE_BACKUP_POLICY['keep_baseline']   # 最老的初始存档
LATEST_KEEP = _SAVE_BACKUP_POLICY['keep_latest']       # 最新 N 份
CPK_BAK_RE = re.compile(r'^(?P<name>.+)\.(?P<stamp>\d{8}-\d{6})\.bak$')
SAVE_BAK_RE = re.compile(r'^my-team\.(?P<tag>[^.]+)\.(?P<stamp>\d{8}-\d{6})\.sqlite3$')


def _stamp_time(stamp):
    try:
        return time.mktime(time.strptime(stamp, '%Y%m%d-%H%M%S'))
    except (TypeError, ValueError):
        return 0.0


def _stamp_taken(stamp):
    try:
        return any(stamp in name for name in os.listdir(BACKUP_DIR))
    except OSError:
        return False


def _op_stamp():
    """这枚时间戳一次操作只取一次：cpk 与存档共用，回滚才能配对。"""
    t = time.time()
    for _ in range(120):
        stamp = time.strftime('%Y%m%d-%H%M%S', time.localtime(t))
        if not _stamp_taken(stamp):
            return stamp
        t += 1
    raise RuntimeError('备份时间戳连续撞号（同一秒写了 120 次？）')


def _index_read():
    doc = _read_json(BACKUP_INDEX, {})
    return doc if isinstance(doc, dict) else {}


def _index_note(stamp, **info):
    """把这次备份写进 index.json（同一 stamp 的 cpk / 存档条目合并，不互相覆盖）。"""
    if SIMULATION:
        return                  # 隔离现场不做备份，也不维护备份索引
    try:
        doc = _index_read()
        cur = doc.get(stamp) if isinstance(doc.get(stamp), dict) else {}
        cur.update(info)
        cur.setdefault('at', time.strftime('%Y-%m-%d %H:%M:%S'))
        doc[stamp] = cur
        _write_json(BACKUP_INDEX, doc)
    except OSError:
        pass                       # 索引写不进去不影响备份本身


def _backup_cpk(path, stamp=None, op='cpk'):
    if SIMULATION:
        return None             # 隔离现场不做备份
    os.makedirs(BACKUP_DIR, exist_ok=True)
    stamp = stamp or _op_stamp()
    dst = os.path.join(BACKUP_DIR, os.path.basename(path) + '.%s.bak' % stamp)
    _assert_sim_path(dst, 'backup:cpk')
    shutil.copy2(path, dst)
    _index_note(stamp, op=op, cpk=os.path.basename(dst))
    return dst


def backup_pairs():
    """备份清单（新 → 老）：每次写操作前的一份 cpk + 一份存档。"""
    cpks, saves = {}, {}
    try:
        names = os.listdir(BACKUP_DIR)
    except OSError:
        names = []
    for name in names:
        m = CPK_BAK_RE.match(name)
        if m:
            cpks[m.group('stamp')] = os.path.join(BACKUP_DIR, name)
            continue
        m = SAVE_BAK_RE.match(name)
        if m:
            saves[m.group('stamp')] = os.path.join(BACKUP_DIR, name)
    idx = _index_read()
    stamps = sorted(set(cpks) | set(saves), reverse=True)
    out = []
    for stamp in stamps:
        meta = idx.get(stamp) if isinstance(idx.get(stamp), dict) else {}
        out.append({'stamp': stamp,
                    'at': meta.get('at') or time.strftime(
                        '%Y-%m-%d %H:%M:%S', time.localtime(_stamp_time(stamp))),
                    'op': meta.get('op') or '',
                    'cpk': cpks.get(stamp), 'save': saves.get(stamp),
                    'approx': False, 'size': _pair_size(cpks.get(stamp), saves.get(stamp))})
    # 老的备份没有同戳（先备份 cpk、几秒后备份存档）→ 把紧挨着的「只有存档」并进「只有 cpk」
    for pair in out:
        if not (pair['cpk'] and not pair['save']):
            continue
        for other in out:
            if other is pair or other.get('taken') or other['cpk'] or not other['save']:
                continue
            dt = _stamp_time(other['stamp']) - _stamp_time(pair['stamp'])
            if not (0 <= dt <= 300):
                continue
            pair['save'], pair['approx'] = other['save'], dt > 2
            pair['size'] += other['size']
            other['taken'] = True
            break
    return [p for p in out if not p.get('taken')]


def _pair_size(cpk, save):
    size = 0
    for base in (cpk, save):
        if not base:
            continue
        for f in (base, base + '-wal', base + '-shm'):
            try:
                size += os.path.getsize(f)
            except OSError:
                pass
    return size


def rollback(stamp=None, dry_run=False):
    """回滚到某次备份：cpk 还原 + 重新发布三份副本 + 存档还原。

    `stamp=None` = 最新一份（= 撤销最近一次写操作）。回滚前会先把「现在」也备份一份，
    所以回滚本身还能再回滚回去。
    """
    if game_running():
        raise RuntimeError('游戏或网关仍在运行，请先完全退出')
    pairs = backup_pairs()
    if not pairs:
        raise RuntimeError('cache\\backups 里没有备份')
    target = pairs[0]
    if stamp:
        target = next((p for p in pairs if p['stamp'] == stamp), None)
        if target is None:
            raise RuntimeError('找不到备份 %s' % stamp)
    path = live_path()
    now_sha = sha256(path) if os.path.isfile(path) else ''
    tgt_sha = sha256(target['cpk']) if target.get('cpk') else now_sha
    plan = {'stamp': target['stamp'], 'at': target['at'], 'op': target['op'],
            'cpk': target['cpk'], 'save': target['save'], 'approx': target['approx'],
            'sha_now': now_sha, 'sha_target': tgt_sha, 'changes': []}
    if target.get('cpk') and tgt_sha != now_sha:
        plan['changes'].append('cpk %s -> %s' % (now_sha[:12], tgt_sha[:12]))
    if target.get('save'):
        plan['changes'].append('存档 ← %s（%s）' % (os.path.basename(target['save']),
                                                   target['at']))
    if dry_run:
        return plan

    # 1) 先备份「现在」：回滚也能再回滚
    pre = _op_stamp()
    if os.path.isfile(path):
        _backup_cpk(path, pre, op='pre-rollback')
    _backup_save('pre-rollback', pre, op='pre-rollback')

    # 2) cpk：换了就写回 + 发布（三份副本 + 两处哈希）
    plan['published'] = None
    if target.get('cpk') and tgt_sha != now_sha:
        tmp = path + '.new'
        shutil.copy2(target['cpk'], tmp)
        try:
            os.replace(tmp, path)
        except OSError as exc:
            try:
                os.remove(tmp)
            except OSError:
                pass
            raise RuntimeError('cpk 写不回去（游戏/网关还开着？）：%s' % exc)
        res = publish(os.path.basename(path))
        _save_state(res.get('new'))
        plan['published'] = res

    # 3) 存档
    if target.get('save'):
        restore_save(target['save'])

    plan['sha_after'] = sha256(path)
    plan['check'] = verify_components()
    plan['ok'] = plan['sha_after'] == tgt_sha and all(ok for _, ok in plan['check'])
    return plan


def restore_save(src):
    """把一份存档备份写回去（含 -wal/-shm，最后 checkpoint 成单文件）。"""
    _assert_sim_path(SAVE, 'restore:save')
    for sfx in ('-wal', '-shm'):
        cur = SAVE + sfx
        if os.path.isfile(cur):
            try:
                os.remove(cur)
            except OSError as exc:
                raise RuntimeError('存档 %s 删不掉（网关还开着？）：%s'
                                   % (os.path.basename(cur), exc))
    tmp = SAVE + '.new'
    shutil.copy2(src, tmp)
    os.replace(tmp, SAVE)
    for sfx in ('-wal', '-shm'):
        s = src + sfx
        if os.path.isfile(s):
            shutil.copy2(s, SAVE + sfx)
    try:
        con = sqlite3.connect(SAVE, timeout=10)
        try:
            con.execute('PRAGMA wal_checkpoint(TRUNCATE)')
        finally:
            con.close()
    except sqlite3.Error:
        pass                       # 合不回去也能用，只是多一对 -wal/-shm


def prune_backups(keep_latest=LATEST_KEEP, keep_baseline=BASELINE_KEEP, dry_run=True):
    """备份轮转：留最老的 `keep_baseline` 份 + 最新 `keep_latest` 份，其余删掉。"""
    pairs = backup_pairs()             # 新 → 旧
    ordered = list(reversed(pairs))    # 旧 → 新
    keep_idx = save_backup.keep_indices(len(ordered), keep_latest=keep_latest,
                                        keep_baseline=keep_baseline)
    keep = set(ordered[i]['stamp'] for i in keep_idx)
    drop = [p for p in pairs if p['stamp'] not in keep]
    files = []
    for p in drop:
        for key in ('cpk', 'save'):
            base = p.get(key)
            if not base:
                continue
            for f in (base, base + '-wal', base + '-shm'):
                if os.path.isfile(f):
                    files.append(f)
    freed = 0
    for f in files:
        try:
            freed += os.path.getsize(f)
        except OSError:
            pass
    if not dry_run:
        for f in files:
            try:
                os.remove(f)
            except OSError:
                pass
        try:
            _write_json(BACKUP_INDEX, {k: v for k, v in _index_read().items() if k in keep})
        except OSError:
            pass
    return {'keep': sorted(keep), 'drop': [p['stamp'] for p in drop],
            'files': files, 'deleted': [os.path.basename(f) for f in files],
            'freed': freed, 'dry_run': dry_run}


def _maybe_prune():
    """写完一份备份后顺手轮转；出任何问题都不能影响刚做完的写操作。"""
    if SIMULATION:
        return None                 # 保留隔离现场的全部备份，不在模拟里轮转
    if os.environ.get('EF27_CARD_LAB_NO_PRUNE'):
        return None
    try:
        return prune_backups(dry_run=False)
    except Exception:              # noqa: BLE001
        return None


def backup_now(op='manual'):
    """手动打一份备份（cpk + 存档，同一枚时间戳），返回配对条目。"""
    stamp = _op_stamp()
    path = live_path()
    cpk = _backup_cpk(path, stamp, op=op) if os.path.isfile(path) else None
    save = _backup_save(op, stamp, op=op)
    return {'stamp': stamp, 'at': time.strftime('%Y-%m-%d %H:%M:%S'),
            'op': op, 'cpk': cpk, 'save': save, 'approx': False,
            'size': _pair_size(cpk, save)}


def attrs_by_card(card_ids=None):
    """一次查出多张卡的 26 项属性（读 gameplayers.json；GUI 批量/随机预览用）。"""
    wanted = {int(x) for x in card_ids} if card_ids else None
    out = {}
    try:
        con = _connect(readonly=True)
        try:
            rows = con.execute('select id, json from gameplayers').fetchall()
        finally:
            con.close()
    except sqlite3.Error:
        return out
    for pid, js in rows:
        try:
            cid = int(pid)
        except (TypeError, ValueError):
            continue
        if wanted is not None and cid not in wanted:
            continue
        try:
            out[cid] = attrs_of(json.loads(js))
        except (TypeError, ValueError):
            continue
    return out


def _write_cpk(path, data):
    _assert_sim_path(path, 'cpk')
    tmp = path + '.new'
    with open(tmp, 'wb') as fh:
        fh.write(data)
    try:
        os.replace(tmp, path)
    except OSError as exc:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise RuntimeError('写不进 %s（游戏/网关还开着？）：%s'
                           % (os.path.relpath(path, ROOT), exc))


def publish(name=None):
    if SIMULATION:
        # live_publish 是从 EF27_GAME_ROOT 推 ROOT 的，必须确认它和 store 同一根。
        for label, path in (('game', os.path.join(ROOT, 'game')),
                            ('release', release_dir()),
                            ('installed', INSTALLED)):
            _assert_sim_path(path, 'publish:' + label)
        if _norm_path(os.environ.get('EF27_GAME_ROOT', '')) != _norm_path(ROOT):
            raise RuntimeError('EF27_GAME_ROOT 未指向模拟 root，拒绝发布')
    name = name or live_cpk_name()
    res = _lp().publish(name=name)
    return res


# ---------------------------------------------------------------- cpk 操作

def apply(dry_run=False):
    """把 components 里所有启用的卡补进 live cpk（已存在就跳过），需要时发布。"""
    if game_running():
        raise RuntimeError('游戏或网关仍在运行，请先完全退出')
    comps = [c for c in load_components() if c.get('enabled', True)]
    if not comps:
        return {'status': 'empty', 'changes': []}

    path = live_path()
    c = read_cpk(path)
    praw = _nc().unwrap(c.read(PLAYER))
    vdraw = _nc().unwrap(c.read(VD))
    araw = _nc().unwrap(c.read(APPEARANCE))
    convraw = _nc().unwrap(c.read(CONV))
    app_changed = False
    conv_changed = False

    changes = []
    try:
        import template as _template
    except ImportError:                        # 被当成包 import 时（lab.store）
        _template = None
    try:
        import appearance as _appearance
    except ImportError:
        _appearance = None
    for comp in comps:
        card_id = int(comp['card_id'])
        template = int(comp.get('template') or 0)
        name = comp['name']
        short = comp.get('short') or name.upper()[:20]
        cur_ids = player_ids(praw)
        rec = app = slot = None
        ref = comp.get('template_ref')
        if ref == 'scratch':
            rec, slot = bytes(PLAYER_REC), bytes(VD_SLOT)
            app = _appearance.default_block() if _appearance else bytes(APP_REC)
            src = comp.get('appearance_from')
            if src:
                app = bytearray(_app_source_block(araw, int(src), ids=cur_ids))
                rng = comp.get('appearance_bytes')
                if rng:
                    lo, hi = int(rng[0]), int(rng[1])
                    for k in range(APP_REC):
                        if not lo <= k <= hi:
                            app[k] = 0
                app = bytes(app)
        elif ref:
            if _template is None:
                raise RuntimeError('读不到 template 模块，没法用自带模板 %s' % ref)
            pack = _template.load(ref)
            if not pack:
                raise RuntimeError('组件 %d 的自带模板 %s 不在了：先 template freeze 重建，'
                                   '或把组件的 template_ref 去掉' % (card_id, ref))
            rec, app, slot = pack['record'], pack['appearance'], pack['vd']
        elif template not in cur_ids:
            info = split_id(card_id)
            old = template
            template = default_template(info['style'], info['agent'], cur_ids, exclude=card_id)
            comp['template'] = template
            changes.append('模板 %d 不在了，改用 %d' % (old, template))
        if card_id in cur_ids:
            i = cur_ids.index(card_id)
            app_i = appearance_index_of(card_id, ids=cur_ids, raw=araw)
            if app_i is None or struct.unpack_from('<I', araw, app_i * APP_REC)[0] != (card_id & 0xFFFFFFFF):
                changes.append('外观表 %d 缺块（可跑 repair-appearance）' % card_id)
            continue
        pos = bisect.bisect_left(cur_ids, card_id)
        praw, added = _insert_player(praw, template, card_id, name, short, record=rec)
        if added:
            changes.append('Player.bin +%d（%s，模板 %s）' % (card_id, name, ref or template))
            araw = insert_appearance(araw, pos, template, card_id, block=app, ids=cur_ids)
            app_pos = appearance_index_of(card_id, ids=player_ids(praw), raw=araw)
            if app_pos is None:
                raise RuntimeError('新卡 %d 插入后找不到外观块' % card_id)
            app_changed = True
            changes.append('外观表 +%d' % card_id)
            edit = comp.get('edit') or {}
            if _record_edit_needed(edit):
                import fields as _fields
                idx = player_ids(praw).index(card_id)
                rec = praw[idx * PLAYER_REC:(idx + 1) * PLAYER_REC]
                new = _fields.apply_record(rec, edit)
                if new != rec:
                    praw = praw[:idx * PLAYER_REC] + new + praw[(idx + 1) * PLAYER_REC:]
                    changes.append('记录字段已写入 %d' % card_id)
            if edit.get('model'):
                import fields as _fields
                blk = araw[app_pos * APP_REC:(app_pos + 1) * APP_REC]
                newblk = _fields.apply_model(blk, edit['model'])
                if newblk != blk:
                    araw = araw[:app_pos * APP_REC] + newblk + araw[(app_pos + 1) * APP_REC:]
                    changes.append('外观模型已写入 %d' % card_id)
            if edit.get('app') and _appearance:
                blk = araw[app_pos * APP_REC:(app_pos + 1) * APP_REC]
                newblk = _appearance.write(blk, edit['app'])
                if newblk != blk:
                    araw = araw[:app_pos * APP_REC] + newblk + araw[(app_pos + 1) * APP_REC:]
                    changes.append('外观字段已写入 %d' % card_id)
        vdraw, added = _insert_vd(vdraw, template, card_id, slot=slot,
                                  name=comp.get('design_name'))
        if added:
            changes.append('PlayerVariationDetail +%d' % card_id)
        rows = comp.get('conv') or {}
        if rows:
            convraw, ch = conv_edit(convraw, add=rows)
            if ch:
                changes += ch
                conv_changed = True

    if not changes:
        return {'status': 'up-to-date', 'changes': [], 'sha256': sha256(path)}

    tables = {PLAYER: praw, VD: vdraw}
    if app_changed:
        tables[APPEARANCE] = araw
    if conv_changed:
        tables[CONV] = convraw
    out = _repack(c, tables)
    if dry_run:
        return {'status': 'dry-run', 'changes': changes,
                'previous': sha256(path), 'target': hashlib.sha256(out).hexdigest()}

    stamp = _op_stamp()
    bak = _backup_cpk(path, stamp, op='apply')
    _write_cpk(path, out)
    res = publish(os.path.basename(path))
    _save_state(res.get('new'))
    check = verify_components()
    pruned = _maybe_prune()
    return {'status': 'applied', 'changes': changes, 'backup': bak, 'backup_stamp': stamp,
            'sha256': res.get('new'), 'published': res, 'check': check, 'pruned': pruned}


def drop(card_ids, dry_run=False, stamp=None):
    """从 live cpk 里删掉这些卡的两张表记录，需要时发布。

    `stamp` 由调用方给（删卡时和存档备份共用一枚，回滚才能成对还原）。
    """
    if game_running():
        raise RuntimeError('游戏或网关仍在运行，请先完全退出')
    path = live_path()
    c = read_cpk(path)
    praw = _nc().unwrap(c.read(PLAYER))
    vdraw = _nc().unwrap(c.read(VD))
    araw = _nc().unwrap(c.read(APPEARANCE))
    convraw = _nc().unwrap(c.read(CONV))
    app_changed = False
    conv_changed = False
    by_id = {}
    for comp in load_components():
        try:
            by_id[int(comp['card_id'])] = comp
        except (KeyError, TypeError, ValueError):
            continue

    changes = []
    for card_id in [int(x) for x in card_ids]:
        cur_ids = player_ids(praw)
        if card_id in cur_ids:
            i = cur_ids.index(card_id)
            app_i = appearance_index_of(card_id, ids=cur_ids, raw=araw)
            if app_i is not None and struct.unpack_from('<I', araw, app_i * APP_REC)[0] == (card_id & 0xFFFFFFFF):
                araw = drop_appearance(araw, i, ids=cur_ids)
                app_changed = True
                changes.append('外观表 -%d' % card_id)
            else:
                changes.append('外观表 %d 位置不对（可跑 repair-appearance）' % card_id)
        praw, gone = _drop_player(praw, card_id)
        if gone:
            changes.append('Player.bin -%d' % card_id)
        vdraw, gone = _drop_vd(vdraw, card_id)
        if gone:
            changes.append('PlayerVariationDetail -%d' % card_id)
        rows = (by_id.get(card_id) or {}).get('conv') or {}
        if rows:
            convraw, ch = conv_edit(convraw, remove=list(rows))
            if ch:
                changes += ch
                conv_changed = True

    if not changes:
        return {'status': 'up-to-date', 'changes': []}

    tables = {PLAYER: praw, VD: vdraw}
    if app_changed:
        tables[APPEARANCE] = araw
    if conv_changed:
        tables[CONV] = convraw
    out = _repack(c, tables)
    if dry_run:
        return {'status': 'dry-run', 'changes': changes, 'previous': sha256(path),
                'target': hashlib.sha256(out).hexdigest()}

    stamp = stamp or _op_stamp()
    bak = _backup_cpk(path, stamp, op='drop')
    _write_cpk(path, out)
    res = publish(os.path.basename(path))
    _save_state(res.get('new'))
    pruned = _maybe_prune()
    return {'status': 'applied', 'changes': changes, 'backup': bak, 'backup_stamp': stamp,
            'sha256': res.get('new'), 'pruned': pruned}


# ---------------------------------------------------------------- 改卡（名字 / 属性）

# parameters 数组里属性的下标（2026-12-11 实测：external-attrs 7093 张卡交叉定位，见 参数映射与OVR.md）
ATTR_INDEX = {
    'offensive_awareness': 14, 'defensive_awareness': 15, 'gk_awareness': 16,
    'dribbling': 17, 'ball_control': 18, 'tight_possession': 19, 'finishing': 20,
    'low_pass': 21, 'lofted_pass': 22, 'heading': 23, 'ball_winning': 24,
    'aggression': 25, 'defensive_engagement': 26, 'set_piece_taking': 27, 'curl': 28,
    'gk_catching': 29, 'gk_clearing': 30, 'gk_reflexes': 31, 'gk_reach': 32,
    'speed': 34, 'physical_contact': 35, 'balance': 36, 'kicking_power': 37,
    'acceleration': 38, 'jump': 39, 'stamina': 40,
}
ATTR_PARAM_KEYS = ('parameters', '_careerplan_base_parameters')


def _check_attr_values(attrs):
    """校验属性名与取值（1~99），返回规整后的 {名字: int}。"""
    out = {str(k): int(v) for k, v in (attrs or {}).items()}
    bad = sorted(a for a in out if a not in ATTR_INDEX)
    if bad:
        raise RuntimeError('未知属性名：%s（可用：%s）'
                           % ('、'.join(bad), '、'.join(sorted(ATTR_INDEX))))
    for attr, value in out.items():
        if not 1 <= value <= 99:
            raise RuntimeError('%s 只能在 1~99：%d' % (attr, value))
    return out


def record_names(rec):
    """Player.bin 一条记录里的 (全名, 短名)。"""
    return (rec[88:149].split(b'\x00')[0].decode('ascii', 'replace'),
            rec[149:210].split(b'\x00')[0].decode('ascii', 'replace'))


def _patch_doc(doc, name=None, attrs=None, position=None, edit=None):
    """就地改一份 payload：名字三件 + parameters 里的属性/位置（两套数组同改）+ 任意 edit。"""
    if name:
        for key in ('name', 'name_en', 'player_name'):
            doc[key] = name
    for key in ATTR_PARAM_KEYS:
        arr = doc.get(key)
        if not isinstance(arr, list) or len(arr) <= max(ATTR_INDEX.values()):
            continue
        if position is not None:
            arr[0] = int(position)          # parameters[0] = 位置下标
        for attr, value in (attrs or {}).items():
            arr[ATTR_INDEX[attr]] = int(value)
    if edit:
        import fields as _fields
        _fields.apply_payload(doc, edit)
    return doc


def _patch_save(card_id, name=None, attrs=None, edit=None):
    """写存档三处 payload（定义 / 池成员 / 实例）。返回写到的表名。"""
    _assert_sim_path(SAVE, 'patch:save')
    con = _connect()
    touched = []
    try:
        for table, key, col, arg in (('managed_cards', 'card_id', 'payload', str(card_id)),
                                     ('growth_members', 'card', 'payload', str(card_id)),
                                     ('gameplayers', 'id', 'json', int(card_id))):
            row = con.execute('select %s from %s where %s=?' % (col, table, key), (arg,)).fetchone()
            if not row:
                continue
            doc = json.loads(row[0])
            _patch_doc(doc, name, attrs, edit=edit)
            con.execute('update %s set %s=? where %s=?' % (table, col, key),
                        (json.dumps(doc, ensure_ascii=False, separators=(',', ':')), arg))
            touched.append(table)
        con.commit()
        try:
            con.execute('PRAGMA wal_checkpoint(TRUNCATE)')
        except sqlite3.Error:
            pass
        return touched
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()


def _edit_has_content(edit):
    """edit 里是否真有要写的东西（空字典 / 只有空组的骨架都算“没有修改”）。"""
    e = edit or {}
    clear = e.get('clear') or {}
    return bool(e.get('fields') or e.get('apt') or e.get('abilities')
                or e.get('skills') or e.get('com') or e.get('app')
                or e.get('remove') or clear.get('skills') or clear.get('com'))


def _record_edit_needed(edit):
    """apply 重放：这份 edit 是否需要动记录字节（含只有 clear 的编辑）。"""
    e = edit or {}
    clear = e.get('clear') or {}
    return bool(e.get('fields') or e.get('apt') or e.get('abilities')
                or e.get('skills') or e.get('com')
                or clear.get('skills') or clear.get('com'))


def _merge_component_edit(comp, edit, name=None, short=None):
    """组件 edit 元数据合并：真卡改完后 apply 重放不回退。无组件返回 None。

    2026-12-13 批次 2 P0-D：传入的必须是 `fields.record_state()` 的**完整状态快照**
    （39 记录字段 / 13 适性 / 26 能力 / 完整 skills+com / 107 外观），不能是 changed-only
    diff。这里按“快照替换”处理；skills/com 出现即表示“先清后写”。
    """
    if not comp:
        return None
    cur = dict(comp.get('edit') or {})
    cur.pop('remove', None)             # 快照是最终状态，旧 remove 指令作废
    import appearance as _appearance
    import fields as _fields
    complete = {'fields': len(_fields.RECORD_SNAPSHOT_KEYS),
                'apt': len(_fields.APT_BITS),
                'abilities': len(_fields.ABILITY_BITS),
                'app': len(_appearance.FIELDS)}
    for key in ('fields', 'apt', 'abilities', 'app'):
        part = (edit or {}).get(key)
        # 只接受完整快照；局部 diff 不覆盖已有配方（changed-only 不得打残组件重放）
        if part and len(part) >= complete[key]:
            cur[key] = dict(part)
    clear = dict(cur.get('clear') or {})
    for key in ('skills', 'com'):
        if key in (edit or {}):
            cur[key] = list(edit.get(key) or [])
            clear[key] = True
    if clear:
        cur['clear'] = clear
    return cur


def update_card(card_id, name=None, short=None, attrs=None, edit=None, dry_run=False):
    """改一张已在 live cpk 里的自制卡：名字（cpk 5 段 + 存档三处）+ 属性（存档 parameters）。

    attrs 的键见 `ATTR_INDEX`，值 1~99。cpk 与存档分两步写：存档失败会把 cpk 回滚。
    """
    if game_running():
        raise RuntimeError('游戏或网关仍在运行，请先完全退出')
    card_id = int(card_id)
    # 防御：空 edit / 只有空组的 edit 一律视为“没有修改”（不得 repack / 备份 / 写存档 / 轮转）。
    if edit is not None and not _edit_has_content(edit):
        edit = None
    attrs = {str(k): int(v) for k, v in (attrs or {}).items()}
    bad = sorted(a for a in attrs if a not in ATTR_INDEX)
    if bad:
        raise RuntimeError('未知属性名：%s（可用：%s）' % ('、'.join(bad), '、'.join(sorted(ATTR_INDEX))))
    for attr, value in attrs.items():
        if not 1 <= value <= 99:
            raise RuntimeError('%s 只能在 1~99：%d' % (attr, value))

    path = live_path()
    c = read_cpk(path)
    praw = _nc().unwrap(c.read(PLAYER))
    player_before_hash = sha256(praw)
    ids = player_ids(praw)
    if card_id not in ids:
        raise RuntimeError('卡 %d 不在 live cpk 的 Player.bin 里' % card_id)
    i = ids.index(card_id)
    rec = praw[i * PLAYER_REC:(i + 1) * PLAYER_REC]
    old_name, old_short = record_names(rec)
    if name is not None:
        name = textutil.ascii_name(name, 'PLAYER%d' % card_id)
    if short is not None:
        short = textutil.ascii_short(short or name, 'PLAYER%d' % card_id)
    new_name = name or old_name
    new_short = short or (old_short if not name else new_name.upper()[:20])
    import appearance as _appearance
    import fields as _fields
    comp = next((c for c in load_components() if int(c.get('card_id', 0)) == card_id), None)

    # 没给名字/短名时直接保留原 400 B 记录（尤其名字字节），
    # 避免 old_name 解码替换字符再编码，把原本的名字改成乱码。
    new_rec = rec if (name is None and short is None) else build_record(rec, card_id, new_name, new_short)
    if attrs:
        # 属性既要写存档 parameters，也要写 400 B 记录里的能力位（两边必须一致，2026-12-13 补）
        new_rec = _fields.apply_record(new_rec, {
            'abilities': {str(ATTR_INDEX[k]): v for k, v in attrs.items()}})
    if edit:
        # 任意已解字段（--set / --unset / --clear），记录与 payload 同改
        new_rec = _fields.apply_record(new_rec, edit)

    # 真卡 107 项外观：按 Player.bin 索引定位同一条 64 B 块（2026-12-13 批次 2）
    app_edit = dict((edit or {}).get('app') or {})
    araw = blk = new_blk = None
    appearance_before_hash = appearance_after_hash = None
    app_before = app_after = {}
    app_changes = {}
    if app_edit or comp is not None:
        araw = _nc().unwrap(c.read(APPEARANCE))
        app_i = appearance_index_of(card_id, ids=ids, raw=araw)
        if app_i is None:
            raise RuntimeError('卡 %d 在 PlayerAppearance 里找不到外观块' % card_id)
        blk = araw[app_i * APP_REC:(app_i + 1) * APP_REC]
        new_blk = _appearance.write(blk, app_edit) if app_edit else blk
        if app_edit:
            appearance_before_hash = sha256(araw)
            app_before = _appearance.read(blk)
            app_after = _appearance.read(new_blk)
            for key in sorted(app_edit):
                if app_before.get(key) != app_after.get(key):
                    app_changes[key] = (app_before.get(key), app_after.get(key))

    # 只影响外观的 edit（app）不进存档；只有需要动 payload 时才备份/写存档。
    save_edit = None
    if edit:
        save_edit = {k: v for k, v in edit.items() if k != 'app'}
        if not any(v for v in save_edit.values()):
            save_edit = None

    changes = []
    name_changed = (new_name, new_short) != (old_name, old_short)
    if name_changed:
        changes.append('Player.bin 名字 %s / %s -> %s / %s'
                       % (old_name, old_short, new_name, new_short))
    elif new_rec != rec:
        changes.append('Player.bin 记录字段已更新')
    if new_rec != rec:
        praw = praw[:i * PLAYER_REC] + new_rec + praw[(i + 1) * PLAYER_REC:]
    if new_blk is not None and new_blk != blk:
        araw = araw[:app_i * APP_REC] + new_blk + araw[(app_i + 1) * APP_REC:]
        changes.append('PlayerAppearance.bin 外观字段 %d 项' % len(app_changes))
    player_after_hash = sha256(praw)
    appearance_after_hash = sha256(araw) if araw is not None else None
    for attr, value in sorted(attrs.items()):
        changes.append('存档 %s = %d' % (attr, value))
    if save_edit:
        changes.append('字段写入 %d 类（记录 + 存档）'
                       % len([k for k, v in save_edit.items() if v not in (None, {}, [])]))

    if not changes:
        return {'status': 'up-to-date', 'changes': []}

    # P0-D：组件配方 = 写后真实状态的完整快照（39/13/26/107 + 完整 skills/com），
    # 不再把 changed-only diff 直接塞进组件元数据。
    comp_edit = None
    if comp is not None:
        snapshot = _fields.record_state(new_rec)
        snapshot['app'] = _appearance.read(new_blk if new_blk is not None else blk)
        comp_edit = _merge_component_edit(comp, snapshot, new_name, new_short)

    repack_tables = {}
    if new_rec != rec:
        repack_tables[PLAYER] = praw
    if new_blk is not None and new_blk != blk:
        repack_tables[APPEARANCE] = araw
    out = _repack(c, repack_tables) if repack_tables else None
    if dry_run:
        target = hashlib.sha256(out).hexdigest() if out is not None else sha256(path)
        return {'status': 'dry-run', 'changes': changes,
                'previous': sha256(path),
                'target': target,
                'name': (old_name, new_name),
                'record_changed': new_rec != rec,
                'appearance_changed': bool(app_changes),
                'appearance_before': {k: v[0] for k, v in app_changes.items()},
                'appearance_after': {k: v[1] for k, v in app_changes.items()},
                'component': bool(comp),
                'component_edit_will_update': bool(comp_edit),
                'player_previous': player_before_hash,
                'player_target': player_after_hash,
                'appearance_previous': appearance_before_hash,
                'appearance_target': appearance_after_hash}

    stamp = _op_stamp()                # cpk 与存档共用一枚：回滚能精确配对
    cpk_bak = None
    if out is not None:
        cpk_bak = _backup_cpk(path, stamp, op='update')
        _write_cpk(path, out)
        try:
            res = publish(os.path.basename(path))
        except Exception:
            if cpk_bak:
                shutil.copy2(cpk_bak, path)
            raise
        _save_state(res.get('new'))
        sha = res.get('new')
    else:
        sha = sha256(path)

    save_bak = None
    save_tables = []
    try:
        if name or attrs or save_edit:
            save_bak = _backup_save('cardlab-update', stamp, op='update')
            save_tables = _patch_save(card_id, new_name if name else None, attrs,
                                      edit=save_edit)
    except Exception as exc:
        if out is not None and cpk_bak:
            shutil.copy2(cpk_bak, path)
            try:
                publish(os.path.basename(path))
            except Exception:                 # noqa: BLE001  回滚发布失败也要让错误继续冒
                pass
        raise RuntimeError('写存档失败，cpk 已回滚（%s）：%s' % (cpk_bak, exc))

    if comp is not None and comp_edit is not None:
        comp['edit'] = comp_edit
        comp['name'] = new_name
        comp['short'] = new_short
        write_component(comp)

    readback = {'ok': False, 'record': False, 'appearance': False}
    try:
        c2 = read_cpk(path)
        praw2 = _nc().unwrap(c2.read(PLAYER))
        ids2 = player_ids(praw2)
        if card_id in ids2:
            j = ids2.index(card_id)
            readback['record'] = praw2[j * PLAYER_REC:(j + 1) * PLAYER_REC] == new_rec
            if app_edit:
                araw2 = _nc().unwrap(c2.read(APPEARANCE))
                app_j = appearance_index_of(card_id, ids=ids2, raw=araw2)
                readback['appearance'] = (app_j is not None and
                                          araw2[app_j * APP_REC:(app_j + 1) * APP_REC] == new_blk)
            else:
                readback['appearance'] = True
            readback['ok'] = readback['record'] and readback['appearance']
    except Exception:                     # noqa: BLE001  回读失败只记录，不影响已完成的写
        pass

    pruned = _maybe_prune()
    return {'status': 'applied', 'changes': changes, 'backup': cpk_bak,
            'backup_stamp': stamp, 'save_backup': save_bak, 'sha256': sha,
            'save_tables': save_tables, 'name': (old_name, new_name),
            'component': bool(comp), 'component_edit_updated': bool(comp_edit),
            'appearance_before': {k: v[0] for k, v in app_changes.items()},
            'appearance_after': {k: v[1] for k, v in app_changes.items()},
            'player_previous': player_before_hash, 'player_target': player_after_hash,
            'appearance_previous': appearance_before_hash,
            'appearance_target': appearance_after_hash,
            'readback': readback, 'pruned': pruned}


def _patch_save_many(plan):
    """一次事务写多张卡的存档三处；返回 {卡号: [写到的表]}。"""
    _assert_sim_path(SAVE, 'patch:save-many')
    con = _connect()
    touched = {}
    try:
        for cid, spec in plan.items():
            for table, key, col, arg in (('managed_cards', 'card_id', 'payload', str(cid)),
                                         ('growth_members', 'card', 'payload', str(cid)),
                                         ('gameplayers', 'id', 'json', int(cid))):
                row = con.execute('select %s from %s where %s=?' % (col, table, key),
                                  (arg,)).fetchone()
                if not row:
                    continue
                doc = json.loads(row[0])
                _patch_doc(doc, spec.get('name'), spec.get('attrs'))
                con.execute('update %s set %s=? where %s=?' % (table, col, key),
                            (json.dumps(doc, ensure_ascii=False, separators=(',', ':')), arg))
                touched.setdefault(cid, []).append(table)
        con.commit()
        try:
            con.execute('PRAGMA wal_checkpoint(TRUNCATE)')
        except sqlite3.Error:
            pass
        return touched
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()


def _norm_plan(plan):
    """校验批量改动清单：{卡号: {'name','short','attrs'}}。"""
    if not plan:
        raise RuntimeError('没有要改的卡')
    out = {}
    for cid, spec in plan.items():
        cid = int(cid)
        spec = dict(spec or {})
        attrs = _check_attr_values(spec.get('attrs'))
        name = spec.get('name')
        if name is not None:
            name = _check_ascii_name(name, '卡 %d 的名字' % cid)
        short = spec.get('short')
        if short is not None:
            short = _check_ascii_name(short, '卡 %d 的短名' % cid)[:20]
        if not (name or short or attrs):
            continue
        out[cid] = {'name': name, 'short': short, 'attrs': attrs}
    if not out:
        raise RuntimeError('清单里没有任何实际改动')
    return out


def _check_ascii_name(name, label='名字'):
    name = textutil.ascii_name(name, 'PLAYER')
    if len(name) > 60:
        raise RuntimeError('%s最多 60 个字符' % label)
    return name


def update_many(plan, dry_run=False):
    """一次改多张卡：名字写 cpk、属性写存档；**cpk 只重打包 + 发布一次**。

    plan: {卡号: {'name': 名字|None, 'short': 短名|None, 'attrs': {属性名: 1..99}}}
    """
    if game_running():
        raise RuntimeError('游戏或网关仍在运行，请先完全退出')
    norm = _norm_plan(plan)
    path = live_path()
    c = read_cpk(path)
    praw = _nc().unwrap(c.read(PLAYER))
    ids = player_ids(praw)
    missing = [cid for cid in norm if cid not in ids]
    if missing:
        raise RuntimeError('这些卡不在 live cpk：%s'
                           % '、'.join(str(x) for x in sorted(missing)))

    changes, names = [], {}
    for cid in sorted(norm):
        spec = norm[cid]
        i = ids.index(cid)
        rec = praw[i * PLAYER_REC:(i + 1) * PLAYER_REC]
        old_name, old_short = record_names(rec)
        name = spec['name'] or old_name
        short = spec['short'] or (old_short if not spec['name'] else name.upper()[:20])
        new_rec = build_record(rec, cid, name, short)
        names[cid] = (old_name, old_short, name, short)
        if new_rec != rec:
            praw = praw[:i * PLAYER_REC] + new_rec + praw[(i + 1) * PLAYER_REC:]
            changes.append('%d 名字 %s / %s -> %s / %s'
                           % (cid, old_name, old_short, name, short))
        for attr, value in sorted(spec['attrs'].items()):
            changes.append('%d 存档 %s = %d' % (cid, attr, value))

    out = _repack(c, {PLAYER: praw}) if any(v[2:] != v[:2] for v in names.values()) else None
    if dry_run:
        return {'status': 'dry-run', 'changes': changes, 'cards': sorted(norm),
                'previous': sha256(path),
                'target': hashlib.sha256(out).hexdigest() if out is not None else sha256(path)}

    stamp = _op_stamp()
    cpk_bak = None
    if out is not None:
        cpk_bak = _backup_cpk(path, stamp, op='batch')
        _write_cpk(path, out)
        try:
            res = publish(os.path.basename(path))
        except Exception:
            shutil.copy2(cpk_bak, path)
            raise
        _save_state(res.get('new'))
        sha = res.get('new')
    else:
        sha = sha256(path)

    try:
        save_bak = _backup_save('cardlab-batch', stamp, op='batch')
        tables = _patch_save_many(norm)
    except Exception as exc:
        if out is not None and cpk_bak:
            shutil.copy2(cpk_bak, path)
            try:
                publish(os.path.basename(path))
            except Exception:              # noqa: BLE001
                pass
        raise RuntimeError('写存档失败，cpk 已回滚（%s）：%s' % (cpk_bak, exc))

    for cid, spec in norm.items():
        comp = next((c for c in load_components()
                     if int(c.get('card_id', 0)) == cid), None)
        if comp and (spec['name'] or spec['short']):
            comp['name'] = names[cid][2]
            comp['short'] = names[cid][3]
            write_component(comp)

    pruned = _maybe_prune()
    return {'status': 'applied', 'changes': changes, 'cards': sorted(norm),
            'backup': cpk_bak, 'backup_stamp': stamp, 'save_backup': save_bak,
            'sha256': sha, 'save_tables': tables, 'pruned': pruned}


def remove_many(card_ids, keep_save=False):
    """一次删多张卡：cpk 只重打包/发布一次，再逐张清存档与组件。

    删卡同样**先备份**：cpk 与存档用同一枚时间戳，删错了 `rollback` 能成对还原。
    """
    if game_running():
        raise RuntimeError('游戏或网关仍在运行，请先完全退出')
    ids = [int(x) for x in card_ids]
    if not ids:
        raise RuntimeError('没有要删的卡')
    comps = {int(c['card_id']) for c in load_components()}
    in_cpk = [cid for cid in ids if cpk_has(cid)]
    if not in_cpk and not (set(ids) & comps):
        raise RuntimeError('cpk 和组件里都没有这些卡')
    stamp = _op_stamp()
    save_bak = None
    if not keep_save:
        save_bak = _backup_save('cardlab-remove', stamp, op='remove')
    res = drop(in_cpk, stamp=stamp) if in_cpk else {'status': 'up-to-date', 'changes': []}
    stats = {}
    if not keep_save:
        for cid in ids:
            stats[cid] = remove_from_team(cid)
    for cid in ids:
        delete_component(cid)
    return {'cpk': res, 'save': stats, 'cards': ids,
            'backup_stamp': stamp, 'save_backup': save_bak}


# ---------------------------------------------------------------- OVR 预演

WEIGHTS = os.path.join(ROOT, 'runtime', 'root', 'outputs', 'reference', 'ovr_weights.json')
# 存档 26 项属性 → ovr_weights.json 里的能力名（12 个名字不同，其余同名）
ATTR_TO_ABILITY = {
    'offensive_awareness': 'attacking_prowess',
    'defensive_awareness': 'defensive_prowess',
    'gk_awareness': 'goalkeeping',
    'gk_catching': 'catching',
    'gk_clearing': 'diving',
    'gk_reflexes': 'reflexes',
    'gk_reach': 'coverage',
    'balance': 'body_control',
    'curl': 'swerve',
    'heading': 'header',
    'set_piece_taking': 'place_kicking',
    'acceleration': 'explosive_power',
}
_WEIGHTS_DOC = None


def _weights():
    global _WEIGHTS_DOC
    if _WEIGHTS_DOC is None:
        _WEIGHTS_DOC = _read_json(WEIGHTS, {}) or {}
    return _WEIGHTS_DOC


def positions():
    """ovr_weights.json 里有的位置（GK / LB / CB / … / CF）。"""
    return sorted(_weights())


def predict_ovr(attrs, position=None):
    """按 ovr_weights.json 预演 OVR（**±5 参考**，游戏内为准，见 参数映射与OVR.md）。

    attrs: {属性名: 值}（26 项里缺的按权重缺失处理，返回 None 表示算不了）。
    """
    doc = _weights()
    if not doc:
        return None
    pos = (position or '').upper()
    if pos not in doc:
        return None
    spec = doc.get(pos) or {}
    abilities = spec.get('abilities') or {}
    total = float(spec.get('intercept') or 0.0)
    for attr, value in (attrs or {}).items():
        name = ATTR_TO_ABILITY.get(attr, attr)
        weight = abilities.get(name)
        if weight is None:
            return None
        try:
            total += float(weight) * float(value)
        except (TypeError, ValueError):
            return None
    return int(round(total))



def _save_state(sha):
    if not sha:
        return
    try:
        doc = _read_json(STATE, {}) or {}
        doc['applied_sha256'] = sha
        doc['applied_at'] = time.strftime('%Y-%m-%dT%H:%M:%S')
        _write_json(STATE, doc)
    except OSError:
        pass


# ---------------------------------------------------------------- 存档

def _backup_save(tag='save', stamp=None, op=None):
    if SIMULATION:
        return None             # 隔离现场不做备份
    stamp = stamp or _op_stamp()
    dst = os.fspath(save_backup.snapshot(
        SAVE, BACKUP_DIR, 'my-team.{tag}.{stamp}.sqlite3', stamp=stamp, tag=tag))
    _index_note(stamp, op=op or tag, save=os.path.basename(dst))
    return dst


def _connect(readonly=False):
    if readonly:
        p = SAVE.replace('\\', '/')
        try:
            con = sqlite3.connect('file:%s?mode=ro' % p, uri=True, timeout=5)
            con.execute('select 1 from sqlite_master limit 1').fetchone()
            return con
        except sqlite3.Error:
            pass
    return sqlite3.connect(SAVE, timeout=10)


def managed_ids():
    try:
        with _connect(readonly=True) as con:
            return {int(r[0]) for r in con.execute('select card_id from managed_cards')}
    except sqlite3.Error:
        return set()


def team_ids():
    try:
        with _connect(readonly=True) as con:
            return {int(r[0]) for r in con.execute('select id from gameplayers')}
    except sqlite3.Error:
        return set()


CARD_TYPE_BY_STYLE = {0x00: 'Standard', 0x10: 'Legendary', 0x30: 'Trending', 0x31: 'Trending',
                      0x32: 'Trending', 0x33: 'Trending', 0x40: 'Featured', 0x50: 'Epic',
                      0x51: 'BigTime', 0x60: 'Highlight', 0x61: 'ShowTime'}


def blank_save(card_id=0, style=0x51, subtype=None):
    """零基线存档行：按真实 schema 造一份全默认 payload（不依赖任何模板卡）。"""
    doc = {
        '_league_id': 0,
        '_nation_id': 0,
        '_overall': 0,
        '_skills': [],
        'acquisition_date': 0,
        'additional_position': [],
        'additional_skill_id': [],
        'assist': 0,
        'default_rarity': 4,
        'gameplayer_id': {'id': int(card_id), 'serial': 0},
        'games': 0,
        'goal': 0,
        'initial_base_national_team_id': 0,
        'initial_base_team_id': 0,
        'initial_booster_id_list': [0, 0, 0],
        'is_lock': 'NO',
        'level_info': {'customize_point': 0, 'exp_current_level': 0,
                       'exp_to_next_level': 188, 'exp_total': 0,
                       'level': 1, 'level_limit': 36},
        'parameters': [0] * 147,
        'play_style': [0, 0],
        'red_card': False,
        'sell_gp': 0,
        'sell_item_list': [],
        'type': 'NORMAL',
        'uniform_number': 0,
    }
    return {'payload': doc,
            'card_type': CARD_TYPE_BY_STYLE.get(int(style) & 0xFF, 'Epic'),
            'subtype': subtype,
            'member': {'pool': 'attack', 'payload': json.loads(json.dumps(doc))}}


def borrow_save(card_id):
    """从一张已有卡的存档行复制一份 save（零基线对照用：只借存档，不借记录）。"""
    card_id = int(card_id)
    con = _connect(readonly=True)
    try:
        row = con.execute('select payload, card_type, subtype from managed_cards where card_id=?',
                          (str(card_id),)).fetchone()
        if not row:
            raise RuntimeError('卡 %d 不在 managed_cards 里（没法借存档行）' % card_id)
        mem = con.execute('select pool, payload from growth_members where card=?',
                          (str(card_id),)).fetchone()
    finally:
        con.close()
    return {'payload': json.loads(row[0]), 'card_type': row[1], 'subtype': row[2],
            'member': ({'pool': mem[0], 'payload': json.loads(mem[1])} if mem else None)}


def seed_save(card_id, template, name, attrs=None, position=None, edit=None, save=None):
    """写卡定义 + 池成员（实例交给 addcard.add_cards）。返回是否新写。

    `attrs` 给了就顺手改 `parameters` 两套数组（出卡时就带上数值，不用再跑一次 update）。
    `edit` 是已解字段的 dict（见 fields.py），会同步进 parameters / 顶层字段。
    `save` 是自带模板的存档行（template.load()['save']）：给了就不再从模板卡读存档。
    """
    con = _connect()
    try:
        if con.execute('select count(*) from managed_cards where card_id=?',
                       (str(card_id),)).fetchone()[0]:
            return False
        if save is not None:
            payload = json.loads(json.dumps(save['payload']))
            card_type, subtype = save.get('card_type'), save.get('subtype')
            mpool = (save.get('member') or {}).get('pool')
            mpayload = (save.get('member') or {}).get('payload')
        else:
            row = con.execute('select fingerprint, payload, card_type, subtype '
                              'from managed_cards where card_id=?', (str(template),)).fetchone()
            if not row:
                raise RuntimeError('模板卡 %d 不在 managed_cards 里' % template)
            payload = json.loads(row[1])
            card_type, subtype = row[2], row[3]
            mrow = con.execute('select pool, payload from growth_members where card=?',
                               (str(template),)).fetchone()
            mpool = mrow[0] if mrow else None
            mpayload = json.loads(mrow[1]) if mrow else None
        for key in ('name', 'name_en', 'player_name'):
            payload[key] = name
        payload['_personal_player_uuid'] = str(uuid.uuid4())
        payload['_studio_native_status'] = 'cardlab'
        # P1-7：借来的 payload 里 gameplayer_id.id 还是来源卡号 → 必须改成目标卡号。
        # 不能动来源卡（payload 已是 deepcopy），serial 沿用 0（实例号由加卡器/团队表分配）。
        gid = payload.get('gameplayer_id')
        if isinstance(gid, dict):
            gid = dict(gid)
            gid['id'] = int(card_id)
            gid['serial'] = 0                 # 新卡还没有实例号，和 blank_save 一致
            payload['gameplayer_id'] = gid
        else:
            payload['gameplayer_id'] = {'id': int(card_id), 'serial': 0}
        _patch_doc(payload, None, attrs, position)
        if edit:
            import fields as _fields
            _fields.apply_payload(payload, edit)
        con.execute('insert into managed_cards(card_id, fingerprint, payload, card_type, subtype, evidence) '
                    'values (?,?,?,?,?,?)',
                    (str(card_id), 'published-record:%d' % card_id,
                     json.dumps(payload, ensure_ascii=False, separators=(',', ':')),
                     card_type, subtype, 'Windows authored record'))
        if mpayload is not None:
            mp = json.loads(json.dumps(mpayload))
            mp['gameplayer_id'] = {'id': card_id, 'serial': 0}
            if isinstance(mp.get('card'), (int, str)):
                mp['card'] = card_id
            _patch_doc(mp, None, attrs, position)
            if edit:
                import fields as _fields
                _fields.apply_payload(mp, edit)
            con.execute('insert into growth_members(pool, card, payload) values (?,?,?)',
                        (mpool, str(card_id),
                         json.dumps(mp, ensure_ascii=False, separators=(',', ':'))))
        con.commit()
        return True
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()


def unseed_save(card_id):
    """删卡定义 + 池成员（实例/仓库/阵容交给 addcard.remove_added）。"""
    con = _connect()
    try:
        con.execute('delete from managed_cards where card_id=?', (str(card_id),))
        con.execute('delete from growth_members where card=?', (str(card_id),))
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()


def add_to_team(card_id):
    card_id, serial, bk = _sk().add_instance(card_id)
    return {'card_id': card_id, 'serial': serial, 'backup': bk}


def remove_from_team(card_id):
    stats = _sk().remove_instances([card_id])
    unseed_save(card_id)
    return stats


# ---------------------------------------------------------------- 卡号

def split_id(card_id):
    card_id = int(card_id)
    return {'style': (card_id >> 40) & 0xFF,
            'agent': (card_id >> 28) & 0xFFF,
            'person': card_id & 0xFFFFFFF}


def make_id(style, agent, person):
    return (int(style) << 40) | (int(agent) << 28) | int(person)


def is_workshop(card_id):
    agent = split_id(card_id)['agent']
    return agent >= 4000 or AGENT_LO <= agent <= AGENT_HI


def taken_ids():
    ids = set(managed_ids()) | set(team_ids())
    ids |= {int(c['card_id']) for c in load_components()}
    try:
        c = read_cpk()
        ids |= set(player_ids(_nc().unwrap(c.read(PLAYER))))
    except (OSError, RuntimeError):
        pass
    return ids


def person_ids(card_ids=None):
    """现有卡号集合 → person 集合（低 28 位）；不读盘时可直接传 taken。"""
    ids = set(card_ids) if card_ids is not None else set(taken_ids())
    return {int(cid) & 0xFFFFFFF for cid in ids}


def person_exists(person, card_ids=None):
    """这个 person 是否已有任意一张卡（cpk / 存档 / 组件都算）。"""
    return int(person) in person_ids(card_ids)


def base_card(person, ids=None):
    """该 Person 的普卡卡号；没有返回 None。

    规则（2026-12-13 用户定）：
      1. `card_id == person` 的官方普卡（style 0x00 / agent 0 / Standard）；
      2. 同 Person 的其它 Standard（style 0x00 / agent 0）普卡；
      3. 找不到返回 None（调用方提示/让用户选特殊卡，不能静默替代）。
    """
    person = int(person)
    ids = (player_ids(_nc().unwrap(read_cpk().read(PLAYER)))
           if ids is None else list(ids))
    cards = [int(cid) for cid in ids if (int(cid) & 0xFFFFFFF) == person]
    if not cards:
        return None
    exact = [cid for cid in cards if cid == person]
    if exact:
        return min(exact)
    standard = []
    for cid in cards:
        info = split_id(cid)
        if info['style'] == 0x00 and info['agent'] == 0:
            standard.append(cid)
    return min(standard) if standard else None


def official_name(person):
    """官方名字：名字表优先（14 位/低 28 位都试），其次普卡名字；没有返回 ''。"""
    person = int(person)
    table = names_table()
    name = (table.get(str(person)) or '').strip()
    if name:
        return name
    return (name_for_card(person) or '').strip()


def next_person(style, agent, taken):
    """自动分配的 person：只在配置号段内（默认 45001..45100）取第一个**真正空**的 person。

    2026-12-13 用户定：号段是**文档配置项** `person_range`（app\\data\\lab\\config.json），
    用完直接报错、不自动越界，防止自造 person 影响面扩大；显式 --person 不受此限。

    2026-12-13 第二批整改：不能只看卡号空不空——如果这个 person 已有别的卡
    （不同 style/agent），仍然算“已存在”，必须跳过，否则“新建 Person”会复用旧人。
    """
    import config
    start, end = config.person_range()
    existing = person_ids(taken)
    for person in range(start, end + 1):
        if person in existing:
            continue
        if make_id(style, agent, person) not in taken:
            return person
    raise RuntimeError('person 号段 %d..%d 已用完（配置项 person_range，见 %s）：'
                       '把号段改大，或用 --person 显式指定' % (start, end, config.path()))


def default_template(style, agent, ids, exclude=None):
    """优先取同设计同 agent 的另一张工坊卡，其次 Kane，其次任意工坊卡。"""
    cands = [c for c in ids if c != exclude]
    same = [c for c in cands if split_id(c)['style'] == style and split_id(c)['agent'] == agent]
    if same:
        return min(same)
    if DEFAULT_TEMPLATE in cands:
        return DEFAULT_TEMPLATE
    for c in cands:
        if is_workshop(c):
            return c
    raise RuntimeError('cpk 里找不到可当模板的工坊卡')


# ---------------------------------------------------------------- 球员（person）

_NAMES = None


def names_table():
    """作者导出的名字表（46,465 条）：key = 14 位卡号 / 低 28 位基础 person 号。"""
    global _NAMES
    if _NAMES is None:
        out = {}
        path = os.path.join(ROOT, 'runtime', 'root', 'outputs', 'reference',
                            'player_editor_names.json.gz')
        try:
            with gzip.open(path, 'rt', encoding='utf-8') as fh:
                raw = json.load(fh)
            for key, value in raw.items():
                out[str(key)] = (next((a for a in reversed(value) if a), '')
                                 if isinstance(value, list) else (value or ''))
        except (OSError, ValueError):
            pass
        _NAMES = out
    return _NAMES


def name_for_card(card_id):
    """卡名兜底：先查 14 位卡号，再查低 28 位。"""
    table = names_table()
    try:
        card_id = int(card_id)
    except (TypeError, ValueError):
        return ''
    for key in (str(card_id), str(card_id & 0xFFFFFFF)):
        if table.get(key):
            return table[key]
    return ''


def design_label(style):
    """0x50 -> '0500'。"""
    return '%02d%02d' % ((int(style) >> 4) & 0xF, int(style) & 0xF)


def person_cards(person, ids=None, managed=None):
    """某个 person 在 cpk 里的全部卡：设计 / agent / 名字 / 是否在存档 / OVR。"""
    person = int(person)
    ids = player_ids(_nc().unwrap(read_cpk().read(PLAYER))) if ids is None else ids
    managed = set(managed_ids()) if managed is None else set(managed)
    cards = []
    for card_id in ids:
        if (card_id & 0xFFFFFFF) != person:
            continue
        info = split_id(card_id)
        cards.append({'card_id': card_id, 'style': info['style'], 'agent': info['agent'],
                      'name': name_for_card(card_id), 'in_cpk': True,
                      'in_save': card_id in managed, 'ovr': None})
    if not cards:
        return []
    try:
        con = _connect(readonly=True)
        try:
            keys = [str(card['card_id']) for card in cards]
            marks = ','.join('?' * len(keys))
            ovr = {}
            for card_id, payload in con.execute(
                    'select card_id, payload from managed_cards where card_id in (%s)' % marks,
                    keys):
                try:
                    doc = json.loads(payload)
                except (TypeError, ValueError):
                    continue
                if doc.get('_overall') is not None:
                    ovr[str(card_id)] = doc['_overall']
            for card in cards:
                card['ovr'] = ovr.get(str(card['card_id']))
        finally:
            con.close()
    except sqlite3.Error:
        pass
    return sorted(cards, key=lambda card: card['card_id'])


def find_people(query, ids=None, managed=None, limit=20):
    """按名字找人：名字表模糊匹配 → 按 person 分组（带该人的卡）。"""
    q = ' '.join(str(query or '').upper().split())
    if not q:
        raise RuntimeError('给个名字来搜（如 "DAVID VILLA"）')
    table = names_table()
    ranked = {}
    for key, name in table.items():
        text = ' '.join(str(name or '').upper().split())
        if not text or q not in text:
            continue
        try:
            card_id = int(key)
        except (TypeError, ValueError):
            continue
        person = card_id & 0xFFFFFFF
        rank = 0 if text == q else (1 if text.startswith(q) else 2)
        best = ranked.get(person)
        if best is None or rank < best[0]:
            ranked[person] = (rank, name)
    ids = player_ids(_nc().unwrap(read_cpk().read(PLAYER))) if ids is None else ids
    managed = set(managed_ids()) if managed is None else set(managed)
    by_person = {}
    for card_id in ids:
        person = card_id & 0xFFFFFFF
        if person in ranked:
            by_person.setdefault(person, []).append(card_id)
    out = []
    for person, (rank, name) in ranked.items():
        if not by_person.get(person):
            continue
        cards = person_cards(person, ids=by_person[person], managed=managed)
        out.append({'person': person, 'name': name, 'rank': rank, 'cards': cards,
                    'designs': sorted({card['style'] for card in cards}),
                    'cloneable': any(card['in_save'] for card in cards)})
    out.sort(key=lambda item: (item['rank'], item['name'], item['person']))
    return out[:limit]


def resolve_person_template(person, style, ids=None, managed=None):
    """该 person 在同设计下可克隆的一张卡（OVR 高优先，其次卡号小）。没有返回 None。"""
    style = int(style)
    cards = [card for card in person_cards(person, ids=ids, managed=managed)
             if card['style'] == style and card['in_save']]
    if not cards:
        return None
    cards.sort(key=lambda card: (-(card['ovr'] if isinstance(card['ovr'], (int, float)) else 0),
                                 card['card_id']))
    return cards[0]


# ---------------------------------------------------------------- 查询 / 自检

def cpk_has(card_id, path=None):
    try:
        c = read_cpk(path)
        return card_id in player_ids(_nc().unwrap(c.read(PLAYER)))
    except (OSError, RuntimeError):
        return False


def verify_components():
    """逐个组件检查 cpk 三张表（Player/VD/外观）+ 存档三行，返回 [(文本, 通过)]。"""
    out = []
    try:
        c = read_cpk()
        ids = player_ids(_nc().unwrap(c.read(PLAYER)))
        vraw = _nc().unwrap(c.read(VD))
        vids = vd_ids(vraw)
        araw = _nc().unwrap(c.read(APPEARANCE))
    except (OSError, RuntimeError) as exc:
        return [('读 live cpk 失败：%s' % exc, False)]
    mapping, orphans, blocks = appearance_layout(ids, araw)
    n_blocks = len(blocks)
    n_aligned = sum(1 for x in mapping if x is not None)
    note = ('，孤立块 %d（保留）' % len(orphans)) if orphans else ''
    out.append(('外观表：%d 块 / %d 条记录，对齐 %d%s'
                % (n_blocks, len(ids), n_aligned, note),
                n_aligned == len(ids)))
    n_rec, tail, misplaced, named = vd_check(vraw)
    out.append(('VD：%d 条记录（168 B/条），残尾 %d B，设计名 %d 条 / 错位 %d'
                % (n_rec, tail, named, misplaced),
                tail == 0 and misplaced == 0))
    managed = managed_ids()
    team = team_ids()
    serials = {}
    try:
        with _connect(readonly=True) as con:
            serials = {int(r[0]): int(r[1]) for r in
                       con.execute('select id, serial from gameplayers')}
    except sqlite3.Error:
        pass

    for comp in load_components():
        cid = int(comp['card_id'])
        ref = comp.get('template_ref')
        if ref == 'scratch':
            out.append(('%d 的模板：零基线（三张表全 0 + 字段全写）' % cid, True))
        elif ref:
            tpl_ok = False
            try:
                import template as _template
                tpl_ok = _template.load(ref) is not None
            except Exception:                  # noqa: BLE001
                tpl_ok = False
            out.append(('%d 的自带模板 %s：%s' % (cid, ref, '在' if tpl_ok else '缺（template freeze 重建）'),
                        tpl_ok))
        in_p = cid in ids
        in_v = cid in vids
        # 只有 Player.bin 必须严格升序；PlayerVariationDetail 是「追加到末尾」的槽位表
        sorted_ok = ids == sorted(ids)
        app_ok = False
        if in_p:
            i = ids.index(cid)
            ai = mapping[i]
            app_ok = (ai is not None and
                      struct.unpack_from('<I', araw, ai * APP_REC)[0] == (cid & 0xFFFFFFFF))
        in_m = cid in managed
        in_t = cid in team
        out.append(('%d %s：Player.bin=%s VD=%s 外观=%s 有序=%s 定义=%s 实例=%s'
                    % (cid, comp.get('name', ''), '有' if in_p else '缺',
                       '有' if in_v else '缺', '有' if app_ok else '缺',
                       '是' if sorted_ok else '否',
                       '有' if in_m else '缺', '有' if in_t else '缺'),
                   in_p and in_v and app_ok and sorted_ok and in_m))
        if in_t and cid in serials:
            out.append(('    实例 serial=%d' % serials[cid], True))
    return out


def status():
    name = live_cpk_name()
    path = live_path()
    cop = copies(name)
    st = _read_json(STATE, {}) or {}
    comps = load_components()
    return {
        'root': ROOT,
        'live': name,
        'on_disk': (sha256(path) if os.path.isfile(path) else ''),
        'recorded': recorded_sha(),
        'copies': cop,
        'copies_consistent': len({v for v in cop.values() if v}) == 1,
        'applied': st.get('applied_sha256'),
        'applied_at': st.get('applied_at'),
        'game_running': game_running(),
        'components': [
            {'card_id': int(c['card_id']), 'name': c.get('name', ''),
             'template': int(c.get('template') or 0), 'file': c.get('_file', ''),
             'workshop': is_workshop(int(c['card_id']))}
            for c in comps
        ],
        'simulation': SIMULATION,
        'iso_run': SIM_RUN,
        'paths': {
            'root': ROOT, 'live': path, 'save': SAVE,
            'installed': INSTALLED, 'components': COMPONENTS_DIR,
            'state': STATE, 'backups': BACKUP_DIR, 'project': PROJ,
        },
    }


def import_component(card_id, template=None):
    """把 cpk 里已经存在的自制卡登记成组件（迁移用）。"""
    c = read_cpk()
    ids = player_ids(_nc().unwrap(c.read(PLAYER)))
    card_id = int(card_id)
    if card_id not in ids:
        raise RuntimeError('cpk 里没有这张卡：%d' % card_id)
    info = split_id(card_id)
    template = (int(template) if template
                else default_template(info['style'], info['agent'], ids, exclude=card_id))
    raw = _nc().unwrap(c.read(PLAYER))
    i = ids.index(card_id)
    names = record_names(raw[i * PLAYER_REC:(i + 1) * PLAYER_REC])
    doc = {
        'format': FMT,
        'id': 'card-%d' % card_id,
        'title': names[0] if names else str(card_id),
        'card_id': card_id,
        'name': names[0] if names else str(card_id),
        'short': (names[1] if len(names) > 1 else names[0] if names else str(card_id))[:20],
        'template': template,
        'style': info['style'],
        'agent': info['agent'],
        'person': info['person'],
        'created': time.strftime('%Y-%m-%dT%H:%M:%S'),
    }
    return write_component(doc)


# ---------------------------------------------------------------- 只读视图（GUI 用，--json 输出）

FACE_DIR = os.path.join(ROOT, 'game', 'PesConsole', 'Content', 'Paks', '~mods', 'CardFace')


def face_files(card_id):
    """这张卡的卡面容器三件（CF<后6位>_P.*），没有就是空列表。"""
    name = 'CF%s_P' % str(card_id)[-6:]
    return [p for p in (os.path.join(FACE_DIR, name + e) for e in ('.pak', '.utoc', '.ucas'))
            if os.path.isfile(p)]


def attrs_of(doc):
    """payload → {属性名: 值}（只取 parameters 里真的有的下标）。"""
    arr = doc.get('parameters') or []
    return {name: arr[i] for name, i in sorted(ATTR_INDEX.items(), key=lambda kv: kv[1])
            if len(arr) > i}


def workshop_templates():
    """工坊卡候选（本工坊号段或吹雪/工坊 agent>=4000 的定义），给 GUI 选模板用。"""
    out = []
    try:
        con = _connect(readonly=True)
        try:
            rows = con.execute('select card_id, payload from managed_cards').fetchall()
        finally:
            con.close()
    except sqlite3.Error:
        return out
    for card_id, payload in rows:
        try:
            cid = int(card_id)
        except (TypeError, ValueError):
            continue
        info = split_id(cid)
        if not is_workshop(cid):
            continue
        try:
            doc = json.loads(payload)
        except (TypeError, ValueError):
            doc = {}
        out.append({'card_id': cid,
                    'name': doc.get('name') or doc.get('player_name') or str(cid),
                    'ovr': doc.get('_overall'),
                    'type': doc.get('type'),
                    'style': info['style'], 'agent': info['agent'], 'person': info['person']})
    return sorted(out, key=lambda c: c['card_id'])


def cards_overview():
    """自制卡一览（组件为准，合并 cpk / 存档 / 卡面三态）。"""
    comps = load_components()
    cpk_ids = set()
    try:
        cpk_ids = set(player_ids(_nc().unwrap(read_cpk().read(PLAYER))))
    except Exception:                         # noqa: BLE001  读不到 cpk 也要能列组件
        pass
    managed = managed_ids()
    team = team_ids()
    out = []
    for comp in comps:
        card_id = int(comp['card_id'])
        info = split_id(card_id)
        face = face_files(card_id)
        out.append({
            'card_id': card_id,
            'name': comp.get('name', ''),
            'short': comp.get('short', ''),
            'template': int(comp.get('template') or 0),
            'style': info['style'], 'agent': info['agent'], 'person': info['person'],
            'enabled': bool(comp.get('enabled', True)),
            'in_cpk': card_id in cpk_ids,
            'in_managed': card_id in managed,
            'in_team': card_id in team,
            'face_files': len(face),
            'installed': card_id in cpk_ids and card_id in managed and card_id in team and len(face) == 3,
        })
    return sorted(out, key=lambda c: c['card_id'])


def card_view(card_id):
    """一张卡的完整只读视图：组件 + cpk 记录 + 存档 payload + 卡面容器。"""
    card_id = int(card_id)
    info = split_id(card_id)
    comp = next((c for c in load_components() if int(c.get('card_id', 0)) == card_id), None)

    names, in_cpk = None, False
    try:
        praw = _nc().unwrap(read_cpk().read(PLAYER))
        ids = player_ids(praw)
        if card_id in ids:
            i = ids.index(card_id)
            names = record_names(praw[i * PLAYER_REC:(i + 1) * PLAYER_REC])
            in_cpk = True
    except Exception:                         # noqa: BLE001
        pass

    payload, instance = None, None
    try:
        con = _connect(readonly=True)
        try:
            row = con.execute('select payload from managed_cards where card_id=?',
                              (str(card_id),)).fetchone()
            if row:
                payload = json.loads(row[0])
            row = con.execute('select json from gameplayers where id=?', (card_id,)).fetchone()
            if row:
                instance = json.loads(row[0])
            pool = con.execute('select pool from growth_members where card=?',
                               (str(card_id),)).fetchone()
        finally:
            con.close()
    except sqlite3.Error:
        pool = None

    src = instance or payload or {}
    face = face_files(card_id)
    return {
        'card_id': card_id,
        'hex': '0x%014X' % card_id,
        'style': info['style'], 'agent': info['agent'], 'person': info['person'],
        'design': '%02d%02d' % (info['style'] >> 4, info['style'] & 0xF),
        'workshop': info['agent'] >= 4000,
        'component': comp,
        'cpk_names': list(names) if names else None,
        'in_cpk': in_cpk,
        'pool': pool[0] if pool else None,
        'payload': payload,
        'instance': instance,
        'name': (names[0] if names else (src.get('name') or '')),
        'short': (names[1] if names and len(names) > 1 else (comp or {}).get('short', '')),
        'attrs': attrs_of(src),
        'face_files': len(face),
        'face_names': [os.path.basename(p) for p in face],
        'installed': in_cpk and bool(payload) and bool(instance) and len(face) == 3,
    }
