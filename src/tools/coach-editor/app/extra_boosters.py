# -*- coding: utf-8 -*-
"""自带增能 3：dinput8.dll 从 data\\client\\pc-team-effects.bin 读取的教练增能附加属性。

文件格式 PCTEAM01：24 字节头 + N * 40 字节记录，每条为
type(u32) + id(u32) + 32 字节 payload。type=3 的 id 是 CoachBooster id，
payload 前 26 字节为各 PC 教练属性列的额外加成（有符号 int8）。

这里只处理已经存在的 type=3 行：read() 每次都重新读文件，update() 只改
这一行的 payload 并重算文件内 FNV-1a64 校验，不新增/删除条目。
"""
import os
import shutil
import struct
import time

MAGIC = b'PCTEAM01'
HEADER_SIZE = 24
RECORD_SIZE = 40
COACH_BOOSTER_TYPE = 3

# dinput8.dll 的 PC 教练详情属性列顺序（labels.4），不要换成 native-booster-accessors 的移动端顺序
ATTRIBUTES = (
    '进攻意识', '控球', '盘球', '紧密控球', '地面传球', '空中传球',
    '射门', '头球', '定位球', '弧线', '速度', '加速', '脚下力量',
    '跳跃', '身体接触', '身体控制', '体力', '防守意识', '抢球',
    '积极性', '防守参与', '守门意识', '接球', '解围', '扑救反应', '扑救范围',
)


def path_for(root):
    return os.path.join(root, 'data', 'client', 'pc-team-effects.bin')


def _fnv1a64(data):
    value = 0xcbf29ce484222325
    for byte in data:
        value = ((value ^ byte) * 0x100000001b3) & 0xffffffffffffffff
    return value


def _load(root):
    path = path_for(root)
    with open(path, 'rb') as fh:
        data = fh.read()
    if len(data) < HEADER_SIZE or data[:8] != MAGIC:
        raise ValueError('不是 PCTEAM01 文件')
    version, count, _checksum = struct.unpack_from('<IIQ', data, 8)
    if version != 1:
        raise ValueError('不支持的 PCTEAM01 版本：%s' % version)
    if len(data) != HEADER_SIZE + count * RECORD_SIZE:
        raise ValueError('PCTEAM01 大小与条数不符')
    return path, data, count


def read(root):
    """每次重新读取 sidecar，返回 {booster_id: [(属性下标, 加成量), ...]}（仅非零项）。"""
    try:
        _path, data, count = _load(root)
    except (OSError, ValueError, struct.error):
        return {}
    out = {}
    for i in range(count):
        off = HEADER_SIZE + i * RECORD_SIZE
        kind, bid = struct.unpack_from('<II', data, off)
        if kind != COACH_BOOSTER_TYPE:
            continue
        values = struct.unpack_from('<26b', data, off + 8)
        rows = [(j, value) for j, value in enumerate(values) if value]
        if rows:
            out[bid] = rows
    return out


def describe(rows):
    return '、'.join('%+d %s' % (amount, ATTRIBUTES[idx]) for idx, amount in rows)


def update(root, booster_id, attr_index, amount, backup_dir=None):
    """改已有 type=3 行的附带属性（整行改成单个 属性+加成量），返回备份路径。"""
    path, data, count = _load(root)
    if _fnv1a64(data[HEADER_SIZE:]) != struct.unpack_from('<Q', data, 16)[0]:
        raise ValueError('PCTEAM01 校验不匹配，文件可能已损坏')
    booster_id, attr_index, amount = int(booster_id), int(attr_index), int(amount)
    if not 0 <= attr_index < len(ATTRIBUTES):
        raise ValueError('属性下标超出 0~25')
    if not 1 <= amount <= 31:
        raise ValueError('加成量必须是 1~31')
    new = bytearray(data)
    found = False
    for i in range(count):
        off = HEADER_SIZE + i * RECORD_SIZE
        kind, bid = struct.unpack_from('<II', new, off)
        if kind == COACH_BOOSTER_TYPE and bid == booster_id:
            payload = off + 8
            new[payload:payload + 26] = b'\0' * 26
            new[payload + attr_index] = amount
            found = True
            break
    if not found:
        raise ValueError('增能 1 的编号 %s 不在附带表内，不能新增增能 3' % booster_id)
    struct.pack_into('<Q', new, 16, _fnv1a64(new[HEADER_SIZE:]))

    backup = None
    if backup_dir:
        os.makedirs(backup_dir, exist_ok=True)
        stamp = time.strftime('%Y%m%d-%H%M%S')
        backup = os.path.join(backup_dir, 'pc-team-effects-%s.bin' % stamp)
        suffix = 1
        while os.path.exists(backup):
            backup = os.path.join(backup_dir, 'pc-team-effects-%s-%d.bin' % (stamp, suffix))
            suffix += 1
        shutil.copy2(path, backup)

    tmp = path + '.tmp'
    with open(tmp, 'wb') as fh:
        fh.write(new)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)
    return backup
