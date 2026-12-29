"""把一段 USM 换进基础包（pc7000）里的某个影片名 —— 追加 + 改指，不重写 955 MB。

做法：
  1. 新记录（53 B 头 + payload）写在**原索引起点**（那里原来是 index，会被覆盖）；
  2. 新索引（index+phi+fdi，与原来等长）写在 新记录之后；
  3. 索引里只改一条编码条目（offset/size → 新记录），并把 phi/fdi 的绝对偏移平移；
  4. 尾部按官方形态：16 字节明文零 + 0x01 + 204 B footer（SHA1 算明文索引）。
  原影片记录留在原位当孤儿，回滚 = 写回原尾部 + 截断。

用法：
    python patch_base_movie.py --pak <pak> --name PlayerCard/0500_316_f02_v.usm --usm <usm> [--apply]
    python patch_base_movie.py --restore <backup.json>

不带 --apply 只打印计划（只读）。
"""
import argparse
import hashlib
import json
import os
import struct
import sys
import time

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))          # work\ef27-movie-pack
import maker

FOOTER = 204
SENTINEL = 0x01
ENTRY_FLAGS = 0xE0000000


def read_tail(f, size):
    f.seek(size - FOOTER)
    foot = f.read(FOOTER)
    magic, ver, ioff, isz = struct.unpack_from('<IIQQ', foot, 0)
    if magic != maker.MAGIC:
        raise SystemExit('不是 v11 pak（footer magic 不符）')
    if ver != 11:
        raise SystemExit('版本不是 11：%d' % ver)
    f.seek(ioff)
    span = size - FOOTER - ioff
    region_stored = f.read(span)
    return dict(magic=magic, ver=ver, ioff=ioff, isz=isz,
                isha=foot[24:44], foot=foot, stored=region_stored, span=span)


def decrypt_region(tail):
    stored = tail['stored']
    if stored[-1] != SENTINEL:
        raise SystemExit('索引区末尾不是 0x01（结构不符）：%r' % stored[-1:])
    body = stored[:-1]
    if stored[4:6] == b'..':
        return body, 'plain'
    if len(body) % 16:
        raise SystemExit('索引区不是 16 倍数：%d' % len(body))
    key = maker.load_key()
    c = maker.Cipher(maker.algorithms.AES(key), maker.modes.ECB()).decryptor()
    return c.update(body) + c.finalize(), 'aes-ecb'


def parse_index(plain, isz):
    mount, p = maker.read_fstring(plain, 0)
    count, = struct.unpack_from('<I', plain, p); p += 4
    seed, = struct.unpack_from('<Q', plain, p); p += 8
    hasphi, = struct.unpack_from('<I', plain, p); p += 4
    phi_off, phi_size = struct.unpack_from('<QQ', plain, p); phi_sha = plain[p + 16:p + 36]; p += 36
    hasfdi, = struct.unpack_from('<I', plain, p); p += 4
    fdi_off, fdi_size = struct.unpack_from('<QQ', plain, p); fdi_sha = plain[p + 16:p + 36]; p += 36
    ents_size, = struct.unpack_from('<I', plain, p); p += 4
    ents = [struct.unpack_from('<III', plain, p + i * 12) for i in range(count)]
    ents_at = p
    return dict(mount=mount, count=count, seed=seed, hasphi=hasphi, hasfdi=hasfdi,
                phi_off=phi_off, phi_size=phi_size, phi_sha=phi_sha,
                fdi_off=fdi_off, fdi_size=fdi_size, fdi_sha=fdi_sha,
                ents_size=ents_size, ents=ents, ents_at=ents_at)


def index_bytes(idx, phi_off, fdi_off, ents):
    b = maker.fstring(idx['mount']) + struct.pack('<IQ', idx['count'], idx['seed'])
    b += struct.pack('<I', 1) + struct.pack('<QQ', phi_off, idx['phi_size']) + idx['phi_sha']
    b += struct.pack('<I', 1) + struct.pack('<QQ', fdi_off, idx['fdi_size']) + idx['fdi_sha']
    b += struct.pack('<I', 12 * len(ents)) + b''.join(struct.pack('<III', *e) for e in ents)
    return maker.pad16(b)


def find_entry_in_fdi(plain, idx, ioff, name):
    """在目录索引里按文件名找 entry（返回 entry 序号与所在目录名）。"""
    at = idx['fdi_off'] - ioff
    dirs, _ = maker.parse_dir_map(plain, at)
    hits = []
    for d, files in dirs:
        for n, entry_off in files:
            if n == name or (d.rstrip('/').endswith(name.split('/')[0]) and n == name.split('/')[-1]):
                hits.append((d, n, entry_off))
    return hits


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--pak')
    ap.add_argument('--name', help='包内相对路径，如 PlayerCard/0500_316_f02_v.usm')
    ap.add_argument('--usm', help='新的 USM 文件')
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--restore', help='回滚用的 backup json')
    args = ap.parse_args()

    if args.restore:
        return do_restore(args.restore)

    for req in ('pak', 'name', 'usm'):
        if not getattr(args, req):
            raise SystemExit('缺 --%s' % req)

    pak = args.pak
    size = os.path.getsize(pak)
    with open(pak, 'rb') as f:
        tail = read_tail(f, size)
    plain, enc = decrypt_region(tail)
    idx = parse_index(plain, tail['isz'])

    print('pak      = %s  (%d B)' % (pak, size))
    print('footer   = ver %d  ioff=%d  index_size=%d  enc=%s  span=%d'
          % (tail['ver'], tail['ioff'], tail['isz'], enc, tail['span']))
    print('mount    = %r  count=%d  seed=0x%08x' % (idx['mount'], idx['count'], idx['seed']))
    print('phi      = @%d %d B   fdi = @%d %d B' % (idx['phi_off'], idx['phi_size'], idx['fdi_off'], idx['fdi_size']))

    # 索引本身必须是 16 倍数、且与 footer 的 SHA1 对得上
    assert hashlib.sha1(plain[:tail['isz']]).digest() == tail['isha'], 'footer 索引 SHA1 不符'
    print('索引 SHA1 = footer OK')

    want = args.name.split('/')[-1]
    hits = find_entry_in_fdi(plain, idx, tail['ioff'], want)
    print('FDI 命中    = %s' % [(d, n, off) for d, n, off in hits])
    if len(hits) != 1:
        raise SystemExit('FDI 里没有唯一命中：%d 个' % len(hits))
    d, n, entry_off = hits[0]
    k = entry_off // 12
    flags, ent_off, ent_size = idx['ents'][k]
    print('目标 entry  = #%d  flags=0x%08x  offset=%d  size=%d' % (k, flags, ent_off, ent_size))

    # 读旧记录头，确认它确实指向一段 USM
    with open(pak, 'rb') as f:
        f.seek(ent_off)
        head = f.read(53)
        z, s1, s2, z2 = struct.unpack_from('<QQQI', head, 0)
        sha = head[28:48]
        payload = f.read(min(s1, 4 * 1024 * 1024))
    stored_ok = (z == 0 and s1 == s2 and z2 == 0 and head[48:53] == b'\0\0\0\0\0')
    print('旧记录      = size=%d  header_ok=%s  head4=%r  flags_stored=%s'
          % (s1, stored_ok, payload[:4], flags == ENTRY_FLAGS))
    if payload[:4] != b'CRID':
        print('  注意：旧记录前 4 字节不是 CRID（可能是压缩条目或不是影片）')

    new = open(args.usm, 'rb').read()
    if new[:4] != b'CRID':
        raise SystemExit('新 USM 开头不是 CRID，拒绝写入')
    rec = maker.record_head(new) + new

    new_rec_off = tail['ioff']                 # 新记录占用原索引的位置
    new_ioff = new_rec_off + len(rec)          # 新索引起点
    delta = new_ioff - tail['ioff']
    ents = list(idx['ents'])
    if new_rec_off >= 1 << 32:
        raise SystemExit('偏移超出 u32')
    ents[k] = (ENTRY_FLAGS, new_rec_off, len(new))

    new_index = index_bytes(idx, idx['phi_off'] + delta, idx['fdi_off'] + delta, ents)
    assert len(new_index) == tail['isz'], '索引长度变了 %d vs %d' % (len(new_index), tail['isz'])
    base = tail['ioff']
    phi_raw = plain[idx['phi_off'] - base: idx['phi_off'] - base + idx['phi_size']]
    fdi_raw = plain[idx['fdi_off'] - base: idx['fdi_off'] - base + idx['fdi_size']]
    region_new = new_index + phi_raw + fdi_raw
    print('region      = %d B（原 %d B）' % (len(region_new), len(plain)))
    assert len(region_new) % 16 == 0

    key = maker.load_key()
    e = maker.Cipher(maker.algorithms.AES(key), maker.modes.ECB()).encryptor()
    stored_new = e.update(region_new) + e.finalize()
    foot_new = (struct.pack('<IIQQ', maker.MAGIC, 11, new_ioff, len(new_index))
                + hashlib.sha1(new_index).digest() + b'\0' * 160)

    print()
    print('计划：')
    print('  新记录  @%d  %d B（53 + %d）' % (new_rec_off, len(rec), len(new)))
    print('  新索引  @%d  %d B；phi +%d，fdi +%d' % (new_ioff, len(new_index), delta, delta))
    print('  footer  idx_off=%d  idx_size=%d' % (new_ioff, len(new_index)))
    print('  文件    %d B -> %d B（+%d B）' % (size, new_ioff + len(region_new) + 1 + FOOTER,
                                             new_ioff + len(region_new) + 1 + FOOTER - size))

    if not args.apply:
        print()
        print('（dry-run，未写盘；加 --apply 才落盘）')
        return 0

    bdir = os.path.join(HERE, 'backups')
    os.makedirs(bdir, exist_ok=True)
    stamp = time.strftime('%Y%m%d-%H%M%S')
    bk = os.path.join(bdir, 'pc7000-tail-%s.bin' % stamp)
    meta = os.path.join(bdir, 'pc7000-tail-%s.json' % stamp)
    with open(pak, 'rb') as f:
        f.seek(tail['ioff'])
        orig_tail = f.read(size - tail['ioff'])
    with open(bk, 'wb') as f:
        f.write(orig_tail)
    with open(meta, 'w', encoding='utf-8') as f:
        json.dump(dict(pak=os.path.abspath(pak), ioff=tail['ioff'], orig_size=size,
                       tail_file=os.path.abspath(bk), name=args.name, usm=os.path.abspath(args.usm),
                       entry_index=k, old_entry=list(idx['ents'][k]),
                       new_entry=[ENTRY_FLAGS, new_rec_off, len(new)],
                       new_ioff=new_ioff, when=stamp), f, ensure_ascii=False, indent=2)
    print('备份      = %s (%d B) + %s' % (bk, len(orig_tail), os.path.basename(meta)))

    with open(pak, 'r+b') as f:
        f.seek(new_rec_off)
        f.write(rec)
        f.seek(new_ioff)
        f.write(stored_new + bytes([SENTINEL]) + foot_new)
        f.truncate()
    print('已写入。')

    # ---- 回读自检（只读尾部，不扫全包）----
    size2 = os.path.getsize(pak)
    with open(pak, 'rb') as f:
        t2 = read_tail(f, size2)
    if t2['ioff'] != new_ioff:
        raise SystemExit('自检失败：footer ioff=%d != %d' % (t2['ioff'], new_ioff))
    plain2, _ = decrypt_region(t2)
    assert hashlib.sha1(plain2[:t2['isz']]).digest() == t2['isha'], '自检失败：索引 SHA1'
    idx2 = parse_index(plain2, t2['isz'])
    f2, o2, s2_ = idx2['ents'][k]
    with open(pak, 'rb') as f:
        f.seek(o2)
        h = f.read(53)
        body = f.read(s2_)
    z, a1, a2, z2 = struct.unpack_from('<QQQI', h, 0)
    ok = (z == 0 and a1 == s2_ and a2 == s2_ and z2 == 0 and h[48:53] == b'\0\0\0\0\0'
          and hashlib.sha1(body).digest() == h[28:48] and body[:4] == b'CRID')
    print('自检      = entry#%d -> offset=%d size=%d 记录完整=%s' % (k, o2, s2_, ok))
    print('回滚命令   = python work\\ef27-movie-pack\\patch_base_movie.py --restore %s' % meta)
    return 0 if ok else 1


def do_restore(meta_path):
    md = json.load(open(meta_path, encoding='utf-8'))
    pak = md['pak']
    size = os.path.getsize(pak)
    print('回滚：%s' % pak)
    print('  当前 %d B -> 恢复 %d B' % (size, md['orig_size']))
    with open(md['tail_file'], 'rb') as f:
        tail = f.read()
    with open(pak, 'r+b') as f:
        f.seek(md['ioff'])
        f.write(tail)
        f.truncate(md['orig_size'])
    size2 = os.path.getsize(pak)
    with open(pak, 'rb') as f:
        t = read_tail(f, size2)
    plain, _ = decrypt_region(t)
    ok = hashlib.sha1(plain[:t['isz']]).digest() == t['isha']
    print('  恢复后 %d B，footer ioff=%d，索引 SHA1 校验=%s' % (size2, t['ioff'], ok))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())

