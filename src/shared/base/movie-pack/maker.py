# -*- coding: utf-8 -*-
"""影片 pak 读 + 写（UE4 pak v11 / Konami 变体：索引与 PHI/FDI 都按 16 字节补零）。

逐字段验证（2026-11-29，三份官方/工坊样本 + 明文样本互证）：
  [记录] × N   53 B 头 + payload
     头 = u64 0 | u64 size | u64 size | u32 0 | SHA1(payload) | u32 0 | u8 0
  [索引]  FString mount | u32 count | u64 seed
          | u32 1 + (u64 off, u64 size, SHA1[20])            ← PHI 位置/大小/哈希
          | u32 1 + (u64 off, u64 size, SHA1[20])            ← FDI 位置/大小/哈希
          | u32 (12*N) + N×(u32 0xE0000000, u32 rec_off, u32 size)   ← 编码条目
  [PHI]   u32 count + N×(u64 pathhash, u32 entry_off) + 目录表
  [FDI]   目录表
  [补零]  17 B（全 0）
  [footer] 204 B = magic 0x5A6F12E1 | ver 11 | idx_off | idx_size | SHA1(索引存储字节) | 5×32B 压缩法名
  索引 / PHI / FDI 各自补 0 到 16 字节对齐（=AES-ECB 可按块加密）。

  目录表 = u32 nDirs + per dir: FString dir + u32 nFiles + per file: FString name + u32 entry_off
  pathhash = FNV-1a64(小写相对路径 UTF-16LE)，初值 0xcbf29ce484222325 + seed

用法：
  python maker.py --list <pak>
  python maker.py --verify-rebuild <pak>        # 解析→重建→比字节（密文 pak 自动解密后比）
  python maker.py --build <out.pak> name=path [name=path ...] [--mount M] [--seed S]
"""
import argparse
import hashlib
import re
import struct
import sys
from pathlib import Path

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

HERE = Path(__file__).resolve().parent
STUDIO = HERE.parents[3]                       # 开发树：EF27-Studio
def _game_root():
    env = os.environ.get('EF27_GAME_ROOT')
    if env:
        return Path(env)
    try:
        raw = (STUDIO / 'root-path.txt').read_text(encoding='utf-8').strip().strip('"')
    except OSError:
        raw = ''
    if raw:
        return Path(raw)
    raise RuntimeError('找不到游戏根目录：设置 EF27_GAME_ROOT 或在 Studio 根目录写 root-path.txt')
ROOT = _game_root()
RECORD_HEAD = 53
MAGIC = 0x5A6F12E1
FNV_BASIS = 0xcbf29ce484222325
FNV_PRIME = 0x100000001b3
M64 = (1 << 64) - 1
ENTRY_FLAGS = 0xE0000000          # 未压缩 + offset/size 都是 32 位

DEFAULT_MOUNT = '../../../PesConsole/Content/Movies/PlayerCard/'


def load_key(master=None):
    master = Path(master) if master else STUDIO / '.dsh' / 'skills' / 'ef27-growth-modding' / 'SKILL.md'
    m = re.search(r'(?i)0x([0-9a-f]{64})', master.read_text('utf-8', 'replace'))
    if not m:
        raise RuntimeError('主手册里找不到 AES key')
    return bytes.fromhex(m.group(1))


# ---------------- 基础 ----------------

def fstring(s):
    b = s.encode('utf-8')
    return struct.pack('<i', len(b) + 1) + b + b'\0'


def read_fstring(b, at):
    n, = struct.unpack_from('<i', b, at)
    if n <= 0:
        return '', at + 4 + 1
    return b[at + 4:at + 4 + n - 1].decode('utf-8', 'replace'), at + 4 + n


def path_hash(rel_path, seed):
    h = (FNV_BASIS + seed) & M64
    for c in rel_path.lower().encode('utf-16-le'):
        h ^= c
        h = (h * FNV_PRIME) & M64
    return h


def pad16(b):
    return b + b'\0' * (-len(b) % 16)


def record_head(payload):
    return (struct.pack('<QQQI', 0, len(payload), len(payload), 0)
            + hashlib.sha1(payload).digest() + struct.pack('<IB', 0, 0))


def make_dir_map(dirs):
    """dirs = [(dir, [(name, entry_off), ...]), ...]，**保持给定顺序**。

    目录名必须像官方那样**以 '/' 结尾**、并带完整父目录链（'/'、'A/'、'A/B/'…），
    否则引擎按 `目录 + 文件名` 拼路径会拼错（2026-11-29 实测：包挂上了但一个文件都看不见）。
    """
    b = struct.pack('<I', len(dirs))
    for d, files in dirs:
        b += fstring(d) + struct.pack('<I', len(files))
        for n, off in files:
            b += fstring(n) + struct.pack('<I', off)
    return b


def dir_chain(dirn):
    """'A/B/C/' -> ['/', 'A/', 'A/B/', 'A/B/C/']；'/' -> ['/']。"""
    if not dirn.endswith('/'):
        dirn += '/'
    out = ['/']
    acc = ''
    for part in [p for p in dirn.split('/') if p]:
        acc += part + '/'
        out.append(acc)
    return out


def parse_dir_map(b, at=0):
    nd, = struct.unpack_from('<I', b, at)
    at += 4
    dirs = []
    for _ in range(nd):
        d, at = read_fstring(b, at)
        nf, = struct.unpack_from('<I', b, at)
        at += 4
        files = []
        for _ in range(nf):
            n, at = read_fstring(b, at)
            off, = struct.unpack_from('<I', b, at)
            at += 4
            files.append((n, off))
        dirs.append((d, files))
    return dirs, at


# ---------------- 读 ----------------

def parse(data, key=None):
    recs, off = [], 0
    while off + RECORD_HEAD <= len(data):
        z, s1, s2, z2 = struct.unpack_from('<QQQI', data, off)
        sha = data[off + 28:off + 48]
        z3, z4 = struct.unpack_from('<IB', data, off + 48)
        payload = data[off + RECORD_HEAD:off + RECORD_HEAD + s1]
        if not (z == 0 and s1 == s2 and z2 == 0 and z3 == 0 and z4 == 0
                and hashlib.sha1(payload).digest() == sha):
            break
        recs.append((off, s1, payload))
        off += RECORD_HEAD + s1
    data_end = off

    foot = data[-204:]
    if struct.unpack_from('<I', foot, 0)[0] != MAGIC:
        raise RuntimeError('不是 v11 pak（尾部 204B 无 magic）')
    ioff, isz = struct.unpack_from('<QQ', foot, 8)
    isha = foot[24:44]
    stored_index = data[ioff:ioff + isz]
    # 索引区 = [密文或明文 core][16 个明文 0][1 字节标志]；标志 0x01 = 索引已加密，0x00 = 明文。
    # 官方加密包是「密文(16 对齐) + 16 个明文 0 + 0x01」；把 16 个 0 也加密进去会导致引擎解密长度错位。
    region = data[ioff:len(data) - 204]
    flag = region[-1] if region else 0
    enc = 'plain'
    if flag == 0x01:
        if key is None:
            raise RuntimeError('索引是密文，需要 key')
        if len(region) % 16 == 1:                 # 旧格式（补零也被加密），保留兼容
            body, tail = region[:-1], b''
        else:
            body, tail = region[:-17], region[-17:]
        if len(body) % 16:
            raise RuntimeError('密文索引区不是 16 倍数：%d' % len(body))
        c = Cipher(algorithms.AES(key), modes.ECB()).decryptor()
        region_plain = c.update(body) + c.finalize() + tail
        enc = 'aes-ecb'
    else:
        region_plain = region
    plain_index = region_plain[:isz]

    mount, p = read_fstring(plain_index, 0)
    count, = struct.unpack_from('<I', plain_index, p)
    p += 4
    seed, = struct.unpack_from('<Q', plain_index, p)
    p += 8
    hasphi, = struct.unpack_from('<I', plain_index, p)
    p += 4
    phi_off, phi_size = struct.unpack_from('<QQ', plain_index, p)
    phi_sha = plain_index[p + 16:p + 36]
    p += 36
    hasfdi, = struct.unpack_from('<I', plain_index, p)
    p += 4
    fdi_off, fdi_size = struct.unpack_from('<QQ', plain_index, p)
    fdi_sha = plain_index[p + 16:p + 36]
    p += 36
    ents_size, = struct.unpack_from('<I', plain_index, p)
    p += 4
    ents = [struct.unpack_from('<III', plain_index, p + i * 12) for i in range(count)]

    def blob(off_, size_):
        return region_plain[off_ - ioff:off_ - ioff + size_]

    phi, fdi = blob(phi_off, phi_size), blob(fdi_off, fdi_size)
    phi_hashes = [(struct.unpack_from('<Q', phi, 4 + i * 12)[0],
                   struct.unpack_from('<I', phi, 8 + i * 12)[0]) for i in range(count)]
    phi_dirs = None
    tail_at = 4 + count * 12
    if len(phi) > tail_at + 4:
        try:
            phi_dirs, _ = parse_dir_map(phi, tail_at)
        except Exception:
            phi_dirs = None
    fdi_dirs, fdi_end = parse_dir_map(fdi)
    pad_start = fdi_off + fdi_size
    return dict(records=recs, data_end=data_end, mount=mount, count=count, seed=seed,
                hasphi=hasphi, phi=(phi_off, phi_size, phi_sha), phi_hashes=phi_hashes,
                phi_dirs=phi_dirs, hasfdi=hasfdi, fdi=(fdi_off, fdi_size, fdi_sha),
                fdi_dirs=fdi_dirs, fdi_end=fdi_end, pad=region_plain[pad_start - ioff:],
                ents=ents, ents_size=ents_size, enc=enc, index=(ioff, isz, isha),
                plain_index=plain_index, region_plain=region_plain, size=len(data))


# ---------------- 写 ----------------

def build(files, mount=DEFAULT_MOUNT, seed=0, encrypt=True, key=None):
    """files = [(相对 mount 的路径, payload)]，路径里可带子目录（用 / 分隔）。

    encrypt=True（默认，与官方 pc9xxx 一致）：把 [索引 + PHI + FDI + 16 B 补零] 整段
    AES-256-ECB 加密后写入，footer 的 SHA1 仍算**明文索引**（实测三份官方 pak 都是这样）。
    """
    data = bytearray()
    ents = []
    dm = {}                                    # dir -> [(name, entry_off)]，保持插入顺序
    for rel, payload in files:
        rec_off = len(data)
        data += record_head(payload) + payload
        entry_off = 12 * len(ents)          # 目录表里存的是"编码条目区"内的偏移，不是记录偏移
        ents.append((rec_off, len(payload)))
        d = rel.rsplit('/', 1)
        dirn = (d[0] + '/') if len(d) == 2 and d[0] else '  '
        dirn = '/'.join(x for x in dirn.split('/') if x) + '/'
        for a in dir_chain(dirn):           # 父目录链（'/'、'A/'、'A/B/'…）都要出现
            dm.setdefault(a, [])
        dm[dirn].append((d[-1], entry_off))

    entries_blob = struct.pack('<I', 12 * len(ents)) + b''.join(
        struct.pack('<III', ENTRY_FLAGS, o, s) for o, s in ents)
    dir_rows = list(dm.items())
    dir_map = make_dir_map(dir_rows)
    phi = pad16(struct.pack('<I', len(ents))
                + b''.join(struct.pack('<QI', path_hash(rel, seed), o) for (rel, _), (o, _) in zip(files, ents))
                + dir_map)
    fdi = pad16(dir_map)

    def index_bytes(phi_off, phi_size, phi_sha, fdi_off, fdi_size, fdi_sha):
        b = fstring(mount) + struct.pack('<IQ', len(ents), seed)
        b += struct.pack('<I', 1) + struct.pack('<QQ', phi_off, phi_size) + phi_sha
        b += struct.pack('<I', 1) + struct.pack('<QQ', fdi_off, fdi_size) + fdi_sha
        b += entries_blob
        return pad16(b)

    ioff = len(data)
    index_len = len(index_bytes(0, 0, b'\0' * 20, 0, 0, b'\0' * 20))
    phi_off = ioff + index_len
    fdi_off = phi_off + len(phi)
    index = index_bytes(phi_off, len(phi), hashlib.sha1(phi).digest(),
                        fdi_off, len(fdi), hashlib.sha1(fdi).digest())
    assert len(index) == index_len

    core = index + phi + fdi                       # 各自已 pad16 → 总长 16 对齐
    assert len(core) % 16 == 0, len(core)
    stored = core
    if encrypt:
        key = key or load_key()
        enc = Cipher(algorithms.AES(key), modes.ECB()).encryptor()
        stored = enc.update(core) + enc.finalize()

    footer = (struct.pack('<IIQQ', MAGIC, 11, ioff, len(index))
              + hashlib.sha1(index).digest() + b'\0' * 160)   # SHA1 算明文索引
    # 末尾：16 个**明文** 0 + 1 字节标志（0x01 加密 / 0x00 明文）—— 与官方/作者包一致
    return bytes(data) + stored + b'\0' * 16 + (b'\x01' if encrypt else b'\x00') + footer


def extract(pak_path, name):
    """从 pak 里按目录名取出一段影片原始字节（只支持"未压缩"条目，官方/工坊影片都是）。

    返回 (payload, 记录偏移, 大小)；找不到返回 None。索引是密文也自动解密。
    """
    data = Path(pak_path).read_bytes()
    info = parse(data, load_key())
    ioff, isz = info['index'][0], info['index'][1]
    # 目录表里给的是"编码条目区"内的偏移；条目变长，用相邻偏移切出本条
    locs = sorted({l for d, fs in info['fdi_dirs'] for n, l in fs})
    loc = None
    for d, fs in info['fdi_dirs']:
        for n, l in fs:
            if n == name:
                loc = l
    if loc is None:
        return None
    ent_at = None
    # 编码条目区在 [索引起点, 索引起点+index_size) 内的位置：紧跟 FDI 引用之后
    buf = info['region_plain']
    mlen, = struct.unpack_from('<i', buf, 0)
    p = 4 + mlen + 12 + 4 + 36 + 4 + 36
    ents_size, = struct.unpack_from('<I', buf, p)
    p += 4
    ent_at = p + loc
    flags, off, size = struct.unpack_from('<III', buf, ent_at)
    ok = off + RECORD_HEAD + size <= len(data)
    if ok:
        z, s1, s2, z2 = struct.unpack_from('<QQQI', data, off)
        ok = z == 0 and s1 == s2 == size and data[off + RECORD_HEAD:off + RECORD_HEAD + 4] == b'CRID'
    if not ok:
        raise RuntimeError('%s 是压缩条目（或偏移校验失败），暂不支持提取' % name)
    return data[off + RECORD_HEAD:off + RECORD_HEAD + size], off, size


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--list', metavar='PAK')
    ap.add_argument('--verify-rebuild', metavar='PAK')
    ap.add_argument('--build', metavar='OUT')
    ap.add_argument('--mount', default=DEFAULT_MOUNT)
    ap.add_argument('--seed', type=lambda x: int(x, 0), default=0)
    ap.add_argument('--plain', action='store_true', help='索引不加密（默认加密，与官方一致）')
    ap.add_argument('files', nargs='*', help='name=path')
    args = ap.parse_args()

    if args.list or args.verify_rebuild:
        p = Path(args.list or args.verify_rebuild)
        info = parse(p.read_bytes(), load_key())
        print('%s  %d B  enc=%s' % (p.name, info['size'], info['enc']))
        print('mount=%r count=%d seed=0x%x index=%d+%d phi=%s fdi=%s'
              % (info['mount'], info['count'], info['seed'], info['index'][0], info['index'][1],
                 info['phi'][:2], info['fdi'][:2]))
        print('dirs: %s' % [(d, len(fs)) for d, fs in info['fdi_dirs']])
        for d, fs in info['fdi_dirs']:
            for n, off in fs[:6]:
                print('   %-26s entry_off=%d' % (n, off))
            if len(fs) > 6:
                print('   ... (%d 个)' % len(fs))
        if args.verify_rebuild:
            by_loc = {}
            for d, fs in info['fdi_dirs']:
                for n, loc in fs:
                    by_loc[loc] = (n if d in ('/', '') else d.rstrip('/') + '/' + n)
            files = []
            for i, (flags, eoff, esize) in enumerate(info['ents']):
                rel = by_loc.get(i * 12)
                if rel is None:
                    raise SystemExit('条目 #%d 在目录表里找不到（loc=%d）' % (i, i * 12))
                rec = next(r for r in info['records'] if r[0] == eoff)
                files.append((rel, rec[2]))
            rebuilt = build(files, info['mount'], info['seed'], encrypt=False)
            orig = p.read_bytes()
            ioff = info['index'][0]
            expected = orig[:ioff] + info['region_plain']
            expected += b'\0' * (len(orig) - 204 - len(expected))
            expected += orig[-204:]
            print('重建 %d B / 原始(解密后) %d B  完全一致=%s'
                  % (len(rebuilt), len(expected), rebuilt == expected))
            phi_off, phi_size, _ = info['phi']
            fdi_off, fdi_size, _ = info['fdi']
            segs = [('data', 0, ioff), ('index', ioff, info['index'][1]),
                    ('phi', phi_off, phi_size), ('fdi', fdi_off, fdi_size),
                    ('pad17', fdi_off + fdi_size, 17), ('footer', len(expected) - 204, 204)]
            for label, at, n in segs:
                ra, ea = rebuilt[at:at + n], expected[at:at + n]
                ndiff = sum(1 for x, y in zip(ra, ea) if x != y)
                first = next((i for i, (x, y) in enumerate(zip(ra, ea)) if x != y), None)
                print('   %-6s @%-10d %7d B  差异 %d%s'
                      % (label, at, n, ndiff, '' if first is None else '  首个 +%d: rebuilt=%02x orig=%02x'
                         % (first, ra[first], ea[first])))
    elif args.build:
        files = []
        for spec in args.files:
            name, _, path = spec.partition('=')
            files.append((name, Path(path).read_bytes()))
        out = build(files, args.mount, args.seed, encrypt=not args.plain)
        Path(args.build).write_bytes(out)
        print('wrote %s  %d B  files=%d  index=%s'
              % (args.build, len(out), len(files), 'plain' if args.plain else 'aes-ecb'))
    return 0


if __name__ == '__main__':
    sys.exit(main())

