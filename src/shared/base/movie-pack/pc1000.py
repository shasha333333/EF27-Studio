# -*- coding: utf-8 -*-
"""读原生 pc1000 的「包存储表」与任意包的原始字节（AES-256-ECB + zlib 逐块）。

用途：写 `~mods` 容器时，需要**和原生完全一致**的包存储记录
（`exports / bundles / imports + import 包 id`），否则引擎加载不完整
（例：ManaTexture 的 `imports=1` 必须指向 `/Game/Movies/PlayerCard/<影片名>` 的包 id，
漏了就会黑屏——2026-11-29 实测）。

CLI：
    python pc1000.py <包路径> [更多包路径...]
        → 打印该包的 exports / bundles / imports / import ids，以及字节数
"""
import re
import struct
import sys
import zlib
from pathlib import Path

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

HERE = Path(__file__).resolve().parent
STUDIO = HERE.parents[3]                       # 开发树：EF27-Studio
def _game_root():
    import os as _os
    env = _os.environ.get('EF27_GAME_ROOT')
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


def load_key(master=None):
    master = Path(master) if master else STUDIO / '.dsh' / 'skills' / 'ef27-growth-modding' / 'SKILL.md'
    text = master.read_text('utf-8', 'replace')
    m = re.search(r'(?i)0x([0-9a-f]{64})', text)
    if not m:
        raise RuntimeError('主手册里找不到 AES key')
    return bytes.fromhex(m.group(1))


class Container:
    def __init__(self, utoc, ucas, key=None):
        self.utoc = Path(utoc).read_bytes()
        self.ucas = Path(ucas).read_bytes()
        b = self.utoc
        self.hsz, = struct.unpack_from('<I', b, 20)
        self.entries, = struct.unpack_from('<I', b, 24)
        self.nblocks, = struct.unpack_from('<I', b, 28)
        self.flags = b[80]
        self.bt = self.hsz + self.entries * 22
        self.ids = [b[self.hsz + i * 12:self.hsz + (i + 1) * 12] for i in range(self.entries)]
        ro = self.hsz + self.entries * 12
        self.ranges = [(int.from_bytes(b[ro + i * 10:ro + i * 10 + 5], 'big'),
                        int.from_bytes(b[ro + i * 10 + 5:ro + (i + 1) * 10], 'big'))
                       for i in range(self.entries)]
        self.blocks = []
        for i in range(self.nblocks):
            p = self.bt + i * 12
            self.blocks.append((int.from_bytes(b[p:p + 5], 'little'),
                                int.from_bytes(b[p + 5:p + 8], 'little'),
                                int.from_bytes(b[p + 8:p + 11], 'little'), b[p + 11]))
        self.cipher = Cipher(algorithms.AES(key or load_key()), modes.ECB())

    def read_chunk(self, i):
        start, size = self.ranges[i]
        if not size:
            return b''
        first, last = start // 65536, (start + size - 1) // 65536
        parts = []
        for bi in range(first, last + 1):
            off, clen, ulen, method = self.blocks[bi]
            nxt = self.blocks[bi + 1][0] if bi + 1 < len(self.blocks) else len(self.ucas)
            take = min((clen + 15) // 16 * 16, max(nxt - off, clen))
            raw = self.ucas[off:off + take]
            if self.flags & 2:                        # Encrypted
                d = self.cipher.decryptor()
                raw = d.update(raw[:len(raw) - len(raw) % 16]) + d.finalize()
            if method == 1:                           # Zlib
                raw = zlib.decompressobj().decompress(raw)
            parts.append(raw[:ulen])
        joined = b''.join(parts)
        skip = start - first * 65536
        return joined[skip:skip + size]

    # ---- 包存储表（chunk 类型 10） ----
    def _load_store(self):
        if getattr(self, '_store', None):
            return self._store
        si = [i for i, c in enumerate(self.ids) if c[11] == 10][0]
        data = self.read_chunk(si)
        total, = struct.unpack_from('<I', data, 28)
        p = 32
        pkg = [struct.unpack_from('<Q', data, p + k * 8)[0] for k in range(total)]
        p += total * 8
        store_len, = struct.unpack_from('<I', data, p)
        raw = data[p + 4:p + 4 + store_len]
        ents = [struct.unpack_from('<4I', raw, k * 16) for k in range(total)]
        counts = [e[2] for e in ents]
        self._store = (pkg, ents, counts, total * 16, raw)
        return self._store


def _package_id(name):
    import sys as _sys
    if str(STUDIO / 'src' / 'shared' / 'base' / 'mod-pack') not in _sys.path:
        _sys.path.insert(0, str(STUDIO / 'src' / 'shared' / 'base' / 'mod-pack'))
    from modpack.uasset import package_id
    return package_id(name)


def record(cont, path):
    pkg, ents, counts, imp_base, raw = cont._load_store()
    k = pkg.index(_package_id(path))
    ex, bu, im, rel = ents[k]
    start = imp_base + sum(counts[:k]) * 8
    ids = [struct.unpack_from('<Q', raw, start + x * 8)[0] for x in range(im)]
    return {'exports': ex, 'bundles': bu, 'imports': ids, 'rel': rel}


def chunk_bytes(cont, path):
    i = cont.ids.index(struct.pack('<QHBB', _package_id(path), 0, 0, 2))
    return cont.read_chunk(i)


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    cont = Container(ROOT / 'game' / 'pak' / 'pc1000_console_win.utoc',
                     ROOT / 'game' / 'pak' / 'pc1000_console_win.ucas')
    for path in sys.argv[1:]:
        rec = record(cont, path)
        data = chunk_bytes(cont, path)
        print('%-70s %6d B  exports=%d bundles=%d imports=%d ids=%s'
              % (path.rsplit('/', 1)[-1], len(data), rec['exports'], rec['bundles'],
                 len(rec['imports']), ['%016X' % i for i in rec['imports']]))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
