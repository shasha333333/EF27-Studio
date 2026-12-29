"""IoStore (eFootball PC) - unencrypted v2/v8 reader + v2 writer.

Ported from the growth workshop (native_iostore.write_container / directory_index, pc_export_io zlib level 6 blocks).
The format follows the public CUE4Parse definitions (Apache-2.0). No encryption, no signing.

读：v2（6.1，Zlib）和 v8（6.2/UE5.7，ReplaceIoChunkHashWithIoHash，Oodle）。
写：仍只写 v2；V3 写容器/新 Zen 资产尚未迁移，避免把旧资产伪装成 V3 输出。
"""
from pathlib import Path
import ctypes
import hashlib
import os
import struct
import zlib

MAGIC = b'-==--==--==--==-'
INV = 0xffffffff
BLOCK = 65536


_OODLE = None


def _oodle():
    """懒加载 Oodle 解压入口（cue4parse/asset-decoder 自带的 native DLL）。"""
    global _OODLE
    if _OODLE is not None:
        return _OODLE
    here = Path(__file__).resolve().parent
    root = here.parents[3]
    env = os.environ.get('EF27_GAME_ROOT')
    if not env:
        studio = here.parents[4]
        try:
            env = (studio / 'root-path.txt').read_text(encoding='utf-8').strip().strip('"')
        except OSError:
            env = ''
    if env:
        root = Path(env)
    cands = [
        os.environ.get('EF27_OODLE_DLL', ''),
        str(root / 'studio' / 'tools' / 'asset-decoder' / 'native' / 'oodle-data-shared.dll'),
        str(here.parents[1] / 'bin' / 'cue4parse' / 'native' / 'oodle-data-shared.dll'),
    ]
    last = None
    for cand in cands:
        if not cand or not os.path.isfile(cand):
            continue
        try:
            dll = ctypes.WinDLL(cand)
            fn = dll.OodleLZ_Decompress
            fn.restype = ctypes.c_ssize_t
            fn.argtypes = [
                ctypes.c_void_p, ctypes.c_ssize_t, ctypes.c_void_p, ctypes.c_ssize_t,
                ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_void_p,
                ctypes.c_ssize_t, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
                ctypes.c_ssize_t, ctypes.c_void_p,
            ]
            _OODLE = fn
            return fn
        except Exception as exc:            # noqa: BLE001
            last = exc
    raise ValueError('Oodle DLL 不可用（需要 studio\\tools\\asset-decoder\\native\\oodle-data-shared.dll）: %s' % last)


def _oodle_decompress(compressed, raw_len):
    fn = _oodle()
    out = ctypes.create_string_buffer(raw_len)
    got = fn(compressed, len(compressed), out, raw_len, 1, 0, 0,
             None, 0, None, None, None, 0, None)
    if got != raw_len:
        raise ValueError('Oodle decompress failed: %s != %d' % (got, raw_len))
    return out.raw[:got]


def _fstring(value):
    raw = value.encode('utf8') + b'\0'
    return struct.pack('<i', len(raw)) + raw


def _read_string(data, offset):
    count = struct.unpack_from('<i', data, offset)[0]
    offset += 4
    if abs(count) > 1 << 20:
        raise ValueError('Invalid IoStore string')
    size = count if count >= 0 else -count * 2
    raw = data[offset:offset + size]
    value = raw[:-1].decode('utf8') if count > 0 else raw[:-2].decode('utf-16-le') if count < 0 else ''
    return value, offset + size


class Container:
    """Reader for UNENCRYPTED v2/v8 containers."""

    def __init__(self, path):
        self.path = Path(path)
        b = self.path.read_bytes()
        if len(b) < 144 or b[:16] != MAGIC or b[16] not in (2, 8):
            raise ValueError('Unsupported IoStore layout')
        self.version = b[16]
        hsz, count, blocks, block_size, method_count, method_width, self.block, index_size, partitions = struct.unpack_from('<9I', b, 20)
        self.flags = b[80]
        if hsz != 144 or block_size != 12 or self.flags & 6 or partitions > 1:
            raise ValueError('Encrypted / signed / unsupported container')
        offset = hsz
        self.chunk_ids = [b[offset + i * 12:offset + (i + 1) * 12] for i in range(count)]
        offset += count * 12
        self.ranges = [(int.from_bytes(b[offset + i * 10:offset + i * 10 + 5], 'big'), int.from_bytes(b[offset + i * 10 + 5:offset + (i + 1) * 10], 'big'))
                       for i in range(count)]
        offset += count * 10
        if self.version >= 5:
            # v5+：chunk offsets 后先有 perfect-hash seeds / chunks-without-perfect-hash 两个数组。
            seed_count = struct.unpack_from('<I', b, 84)[0]
            nohash_count = struct.unpack_from('<I', b, 96)[0]
            offset += seed_count * 4 + nohash_count * 4
        self.blocks = [b[offset + i * 12:offset + (i + 1) * 12] for i in range(blocks)]
        offset += blocks * 12
        self.methods = [b[offset + i * method_width:offset + (i + 1) * method_width].rstrip(b'\0').decode() for i in range(method_count)]
        offset += method_count * method_width
        index = b[offset:offset + index_size]
        self.paths = {}
        if self.flags & 8:
            self._index(index)

    def _index(self, b):
        mount, offset = _read_string(b, 0)
        nd = struct.unpack_from('<I', b, offset)[0]
        offset += 4
        dirs = [struct.unpack_from('<4I', b, offset + i * 16) for i in range(nd)]
        offset += nd * 16
        nf = struct.unpack_from('<I', b, offset)[0]
        offset += 4
        files = [struct.unpack_from('<3I', b, offset + i * 12) for i in range(nf)]
        offset += nf * 12
        ns = struct.unpack_from('<I', b, offset)[0]
        offset += 4
        strings = []
        for _ in range(ns):
            value, offset = _read_string(b, offset)
            strings.append(value)
        stack = [(0, mount)]
        while stack:
            idx, prefix = stack.pop()
            _, child, _, item = dirs[idx]
            while item != INV:
                name, item, chunk = files[item]
                self.paths[prefix + strings[name]] = chunk
            while child != INV:
                stack.append((child, prefix + strings[dirs[child][0]] + '/'))
                child = dirs[child][2]

    def read_chunk(self, index):
        start, size = self.ranges[index]
        if not size:
            return b''
        first, last = start // self.block, (start + size - 1) // self.block
        out = bytearray()
        with self.path.with_suffix('.ucas').open('rb') as f:
            for i in range(first, last + 1):
                b = self.blocks[i]
                f.seek(int.from_bytes(b[:5], 'little'))
                raw = f.read(int.from_bytes(b[5:8], 'little'))
                if b[11]:
                    method = self.methods[b[11] - 1]
                    if method == 'Zlib':
                        raw = zlib.decompress(raw)
                    elif method == 'Oodle':
                        raw = _oodle_decompress(raw, int.from_bytes(b[8:11], 'little'))
                    else:
                        raise ValueError('Unsupported IoStore compression: %s' % method)
                if len(raw) != int.from_bytes(b[8:11], 'little'):
                    raise ValueError('IoStore block size mismatch')
                out += raw
        skip = start - first * self.block
        return bytes(out[skip:skip + size])

    def read(self, path):
        return self.read_chunk(self.paths[path])


def directory_index(paths, mount='../../../'):
    strings, indices, dirs, files = [], {}, [[INV, INV, INV, INV]], []
    children = {0: {}}

    def intern(value):
        if value not in indices:
            indices[value] = len(strings)
            strings.append(value)
        return indices[value]
    for path, chunk in sorted(paths.items()):
        if path.startswith('/') or '..' in path.split('/') or '\\' in path:
            raise ValueError('Invalid output resource path')
        parts = path.split('/')
        parent = 0
        for part in parts[:-1]:
            if part not in children[parent]:
                idx = len(dirs)
                children[parent][part] = idx
                children[idx] = {}
                dirs.append([intern(part), INV, dirs[parent][1], INV])
                dirs[parent][1] = idx
            parent = children[parent][part]
        files.append([intern(parts[-1]), dirs[parent][3], chunk])
        dirs[parent][3] = len(files) - 1
    return (_fstring(mount) + struct.pack('<I', len(dirs)) + b''.join(struct.pack('<4I', *d) for d in dirs)
            + struct.pack('<I', len(files)) + b''.join(struct.pack('<3I', *f) for f in files)
            + struct.pack('<I', len(strings)) + b''.join(_fstring(s) for s in strings))


def _compressed(raw, block_size=BLOCK):
    for i in range(0, len(raw), block_size):
        part = raw[i:i + block_size]
        value = zlib.compress(part, 6)
        yield (value, len(part), 1) if len(value) < len(part) else (part, len(part), 0)


def write_container(path, chunks, paths, container_id, block_size=BLOCK):
    """Write <path>.utoc + .ucas (unencrypted, zlib blocks); every chunk is read back and hash-checked."""
    path = Path(path)
    if path.exists() or path.with_suffix('.ucas').exists():
        raise ValueError('Output container already exists: ' + str(path))
    if len({cid for cid, _ in chunks}) != len(chunks) or any(len(cid) != 12 for cid, _ in chunks):
        raise ValueError('Invalid or duplicate output chunk identity')
    blocks, ranges, metas = [], [], []
    logical = 0
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.with_suffix('.ucas').open('xb') as f:
        for _, raw in chunks:
            uses_compression = False
            ranges.append(logical.to_bytes(5, 'big') + len(raw).to_bytes(5, 'big'))
            for encoded, original, method in _compressed(raw, block_size):
                uses_compression |= bool(method)
                blocks.append(f.tell().to_bytes(5, 'little') + len(encoded).to_bytes(3, 'little') + original.to_bytes(3, 'little') + bytes([method]))
                f.write(encoded)
            logical += ((len(raw) + block_size - 1) // block_size) * block_size
            metas.append(hashlib.sha1(raw).digest() + b'\0' * 12 + bytes([int(uses_compression)]))
    index = directory_index(paths)
    header = bytearray(144)
    header[:16] = MAGIC
    header[16] = 2
    struct.pack_into('<9I', header, 20, 144, len(chunks), len(blocks), 12, 1, 32, block_size, len(index), 0)
    struct.pack_into('<Q', header, 56, container_id)
    header[80] = 1 | 8
    path.write_bytes(bytes(header) + b''.join(cid for cid, _ in chunks) + b''.join(ranges) + b''.join(blocks)
                     + b'Zlib' + b'\0' * 28 + index + b''.join(metas))
    check = Container(path)
    if check.paths != {('../../../' + p): i for p, i in paths.items()}:
        raise ValueError('Generated IoStore directory verification failed')
    for i, (_, raw) in enumerate(chunks):
        if hashlib.sha256(check.read_chunk(i)).digest() != hashlib.sha256(raw).digest():
            raise ValueError('Generated IoStore read-back verification failed')
    return check
