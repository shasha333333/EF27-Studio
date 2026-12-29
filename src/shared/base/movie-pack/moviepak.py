# -*- coding: utf-8 -*-
"""影片 pak 只读解析（`PCWorkshop_Movies_P` / `PCGrowth_StockMiniMovies_P` / `EfIntro_P`）。

容器结构（2026-11-29 拆解并逐条 SHA1 校验）：

    [记录] × N         每条 = 53 字节头 + payload
        头 = u64 0 | u64 size | u64 size | u32 0 | SHA1(payload)[20] | u32 0 | u8 0
    [目录索引]          AES-256-ECB 加密（Konami 的 AES key）；EfIntro_P.pak 是**明文**索引
        解密后开头 = u32(len) + "../../../PesConsole/Content/Movies/PlayerCard/" + 条目数 + ...
    [补零]              索引之后补 0 到文件尾

索引里的名字就是游戏请求的影片名：
  - 官方卡：`<设计>_<期次>_<槽>_v.usm`（如 `0501_256_f02_v.usm`）
  - 自制/工坊卡：`<hash>_v.usm`（如 `c09052fce286_v.usm`，对应 filenameConvTable 的 agent≥4000 映射）

用法：
    python moviepak.py <a.pak> [b.pak ...]           # 打印记录条数 / 索引解密结果
    python moviepak.py <a.pak> --dump-index out.bin  # 把解密后的索引落盘，供继续分析条目字段
"""
import argparse
import hashlib
import re
import struct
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


def load_key(master=None):
    """AES key 只从主 skill 手册读，不打印、不落盘。"""
    master = Path(master) if master else STUDIO / '.dsh' / 'skills' / 'ef27-growth-modding' / 'SKILL.md'
    text = master.read_text('utf-8', 'replace')
    m = re.search(r'(?i)0x([0-9a-f]{64})', text)
    if not m:
        raise RuntimeError('主手册里找不到 AES key')
    return bytes.fromhex(m.group(1))


def records(data):
    """按 53 字节头扫出所有记录；返回 [(offset, size, sha_ok)]。"""
    out = []
    off = 0
    while off + RECORD_HEAD <= len(data):
        zero, size1, size2 = struct.unpack_from('<QQQ', data, off)
        u32_24, = struct.unpack_from('<I', data, off + 24)
        sha = data[off + 28:off + 48]
        u32_48, = struct.unpack_from('<I', data, off + 48)
        u8_52 = data[off + 52]
        payload = data[off + RECORD_HEAD:off + RECORD_HEAD + size1]
        ok = (zero == 0 and size1 == size2 and u32_24 == 0 and u32_48 == 0 and u8_52 == 0
              and hashlib.sha1(payload).digest() == sha)
        if not ok:
            break
        out.append((off, size1, True))
        off += RECORD_HEAD + size1
    return out


def index_blob(data):
    """记录之后的字节 = 目录索引（可能被加密）。"""
    recs = records(data)
    end = recs[-1][0] + RECORD_HEAD + recs[-1][1] if recs else 0
    return data[end:]


def looks_plain(blob):
    """明文索引：开头是 u32 长度 + 可打印的挂载点（`../../../...`）。"""
    if len(blob) < 8:
        return False
    n, = struct.unpack_from('<i', blob, 0)
    if not (4 <= n <= 512) or len(blob) < 4 + n:
        return False
    head = blob[4:4 + n]
    return b'..' in head and all(32 <= c < 127 or c == 0 for c in head)


def decrypt_index(blob, key=None):
    """AES-256-ECB 解密；本来就是明文（如 EfIntro_P.pak）就原样返回。"""
    if looks_plain(blob):
        return blob
    key = key or load_key()
    n = len(blob) - len(blob) % 16
    c = Cipher(algorithms.AES(key), modes.ECB()).decryptor()
    return c.update(blob[:n]) + c.finalize()


def read_mount(plain):
    n, = struct.unpack_from('<i', plain, 0)
    raw = plain[4:4 + n]
    return raw.split(b'\0')[0].decode('utf-8', 'replace'), 4 + n


def main():
    ap = argparse.ArgumentParser(description='影片 pak 只读解析')
    ap.add_argument('paks', nargs='+')
    ap.add_argument('--dump-index', metavar='OUT', help='把解密后的索引写到这个文件')
    args = ap.parse_args()
    key = load_key()
    for p in args.paks:
        data = Path(p).read_bytes()
        recs = records(data)
        print('== %s  %d B' % (Path(p).name, len(data)))
        print('   记录 %d 条，SHA1 全部校验通过：%s' % (len(recs), all(r[2] for r in recs)))
        print('   记录结束于 %d，索引 %d B' % (recs[-1][0] + RECORD_HEAD + recs[-1][1] if recs else 0,
                                              len(index_blob(data))))
        plain = decrypt_index(index_blob(data), key)
        note = '明文' if looks_plain(index_blob(data)) else 'AES-ECB 加密'
        print('   索引形态：%s' % note)
        try:
            mount, off = read_mount(plain)
            print('   mount=%r  之后 u32=%d' % (mount, struct.unpack_from('<I', plain, off)[0]))
        except Exception as exc:                      # noqa: BLE001
            print('   索引解析失败：%r' % (exc,))
        if args.dump_index:
            Path(args.dump_index).with_name(Path(args.dump_index).stem + '-' + Path(p).stem + '.bin') \
                .write_bytes(plain)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
