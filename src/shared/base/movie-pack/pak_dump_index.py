# -*- coding: utf-8 -*-
"""把一个 pak 的 index + PHI + FDI + 编码条目区解密落盘（只读），便于逐字节分析。

整段 [index_offset, footer) 当作一个 AES-ECB 缓冲区（Konami 就是这么写的）；
明文 pak（EfIntro/AAA 等）直接切。

用法：python pak_dump_index.py <pak> <outdir>
"""
import re
import struct
import sys
from pathlib import Path

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

STUDIO = Path(__file__).resolve().parents[4]
ROOT = STUDIO
MAGIC = 0x5A6F12E1


def load_key():
    m = re.search(r'(?i)0x([0-9a-f]{64})',
                  (STUDIO / '.dsh' / 'skills' / 'ef27-growth-modding' / 'SKILL.md').read_text('utf-8', 'replace'))
    return bytes.fromhex(m.group(1))


def main():
    pak, outdir = Path(sys.argv[1]), Path(sys.argv[2])
    outdir.mkdir(parents=True, exist_ok=True)
    key = load_key()
    with open(pak, 'rb') as fh:
        fh.seek(0, 2)
        size = fh.tell()
        fh.seek(size - 204)
        foot = fh.read(204)
        assert struct.unpack_from('<I', foot, 0)[0] == MAGIC, 'not a v11 pak'
        ioff, isz = struct.unpack_from('<QQ', foot, 8)
        foot_off = size - 204
        fh.seek(ioff)
        raw = fh.read(foot_off - ioff)
    if raw[4:14] == b'../../':
        buf = raw
        note = 'plain'
    else:
        n = len(raw) - len(raw) % 16
        c = Cipher(algorithms.AES(key), modes.ECB()).decryptor()
        buf = c.update(raw[:n]) + c.finalize()
        note = 'aes-ecb'

    n, = struct.unpack_from('<i', buf, 0)
    p = 4 + n
    count, = struct.unpack_from('<I', buf, p)
    p += 4
    seed, = struct.unpack_from('<Q', buf, p)
    p += 8
    hasphi, = struct.unpack_from('<I', buf, p)
    p += 4
    phi = struct.unpack_from('<QQ', buf, p) if hasphi else None
    (buf[p:p + 20], )
    if hasphi:
        p += 36
    hasfdi, = struct.unpack_from('<I', buf, p)
    p += 4
    fdi = struct.unpack_from('<QQ', buf, p) if hasfdi else None
    if hasfdi:
        p += 36

    tag = pak.stem
    (outdir / ('index-%s.bin' % tag)).write_bytes(buf)
    print('%s size=%d idx=%d+%d count=%d seed=0x%x enc=%s phi=%s fdi=%s trailer=%d'
          % (pak.name, size, ioff, isz, count, seed, note, phi, fdi, len(buf) - p))
    for label, spec in (('phi', phi), ('fdi', fdi)):
        if not spec:
            continue
        off, sz = spec
        blob = buf[off - ioff:off - ioff + sz]
        (outdir / ('%s-%s.bin' % (label, tag))).write_bytes(blob)
        print('  %-3s off=%d size=%d -> %s' % (label, off, sz, outdir / ('%s-%s.bin' % (label, tag))))
    (outdir / ('entries-%s.bin' % tag)).write_bytes(buf[p:])
    print('  entries %d B -> entries-%s.bin' % (len(buf) - p, tag))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
