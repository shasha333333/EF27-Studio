# -*- coding: utf-8 -*-
"""UE4 pak v11 footer/index 探针（只读，用 seek，不整份读入）。

footer = 末尾 204 B：magic(4) ver(4) idx_off(8) idx_size(8) sha1(20) + 5×32B 压缩法名字槽
index  = mount(FString) count(u32) seed(u64) hasPathHash(u32)+(off,size,sha1) hasFullDir(...)+(...) + 编码条目
"""
import hashlib
import re
import struct
import sys
from pathlib import Path

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

MAGIC = 0x5A6F12E1
STUDIO = Path(__file__).resolve().parents[4]
ROOT = STUDIO


def load_key(master=None):
    master = Path(master) if master else STUDIO / '.dsh' / 'skills' / 'ef27-growth-modding' / 'SKILL.md'
    m = re.search(r'(?i)0x([0-9a-f]{64})', master.read_text('utf-8', 'replace'))
    if not m:
        raise RuntimeError('no key')
    return bytes.fromhex(m.group(1))


def parse_index(b, key):
    """返回 dict；index 若是密文则解出 plain。"""
    info = {}
    n, = struct.unpack_from('<i', b, 0)
    plain = None
    note = ''
    if 4 <= n <= 512 and len(b) >= 4 + n and b[4:4 + n].split(b'\0')[0].startswith(b'..'):
        plain, note = b, 'plain'
    else:
        cnt = len(b) - len(b) % 16
        c = Cipher(algorithms.AES(key), modes.ECB()).decryptor()
        cand = c.update(b[:cnt]) + c.finalize()
        n2, = struct.unpack_from('<i', cand, 0)
        if 4 <= n2 <= 512 and cand[4:4 + n2].split(b'\0')[0].startswith(b'..'):
            plain, note = cand, 'aes-ecb'
        else:
            return {'err': 'index 无法识别（前 4B=%d）' % n}
    info['enc'] = note
    info['mount'] = plain[4:4 + n2 if note == 'aes-ecb' else 4 + n].split(b'\0')[0].decode('utf-8', 'replace')
    p = 4 + (n2 if note == 'aes-ecb' else n)
    info['count'], = struct.unpack_from('<I', plain, p)
    p += 4
    info['seed'], = struct.unpack_from('<Q', plain, p)
    p += 8
    info['hasPHI'], = struct.unpack_from('<I', plain, p)
    p += 4
    if info['hasPHI']:
        off, size = struct.unpack_from('<QQ', plain, p)
        info['phi'] = (off, size)
        p += 36
    info['hasFDI'], = struct.unpack_from('<I', plain, p)
    p += 4
    if info['hasFDI']:
        off, size = struct.unpack_from('<QQ', plain, p)
        info['fdi'] = (off, size)
        p += 36
    info['trail_len'] = len(b) - p
    info['trail'] = b[p:]
    info['plain'] = plain
    return info


def probe(paths, out_path):
    key = load_key()
    lines = []

    def emit(s):
        lines.append(s)

    for spec in paths:
        for p in sorted(Path().glob(spec)) if '*' in spec else [Path(spec)]:
            with open(p, 'rb') as fh:
                fh.seek(0, 2)
                size = fh.tell()
                if size < 204:
                    emit('%-40s %10d  too small' % (p.name, size))
                    continue
                fh.seek(size - 204)
                foot = fh.read(204)
            magic, ver = struct.unpack_from('<II', foot, 0)
            if magic != MAGIC:
                emit('%-40s %10d  no footer' % (p.name, size))
                continue
            ioff, isz = struct.unpack_from('<QQ', foot, 8)
            isha = foot[24:44]
            comp = [foot[44 + 32 * i:44 + 32 * (i + 1)].split(b'\0')[0] for i in range(5)]
            with open(p, 'rb') as fh:
                fh.seek(ioff)
                raw = fh.read(isz)
            ok_raw = hashlib.sha1(raw).digest() == isha
            info = parse_index(raw, key)
            emit('%-40s %10d ver=%d idx=%d+%d sha1(raw)=%s comp=%s'
                 % (p.name, size, ver, ioff, isz, ok_raw, [c for c in comp if c]))
            if 'err' in info:
                emit('    %s' % info['err'])
                continue
            emit('    enc=%s mount=%r count=%d seed=0x%x hasPHI=%d phi=%s hasFDI=%d fdi=%s trail=%dB'
                 % (info['enc'], info['mount'], info['count'], info['seed'], info['hasPHI'],
                    info.get('phi'), info['hasFDI'], info.get('fdi'), info['trail_len']))
            t = info['trail']
            if t:
                hx = ' '.join('%02x' % c for c in t[:48])
                emit('    trail[0:%d]=%s' % (min(48, len(t)), hx))
            if info['count']:
                emit('    per_entry=%.3f' % (info['trail_len'] / info['count']))
    Path(out_path).write_text('\n'.join(lines), 'utf-8')
    print('wrote %s (%d lines)' % (out_path, len(lines)))


if __name__ == '__main__':
    probe(sys.argv[1:-1], sys.argv[-1])
