"""把一张图写进官方卡 162114（普卡 / BC3 180×180），用放大后的预算写满画质。

    python -B set_image.py <图片>          # 只算，不写
    python -B set_image.py <图片> --apply  # 写盘（改 ucas 块 + utoc 哈希槽）

前提：先跑过 expand_test.py --apply（块预算已放大、restore.json 存在）。
还原：还原.cmd（恢复原 utoc + 截断 ucas）。
"""

import hashlib
import json
import os
import struct
import sys

import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
STUDIO = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
import pc1000_portrait as _P
ROOT = _P.ROOT
sys.path.insert(0, HERE)
from PIL import Image  # noqa: E402

import pc1000_portrait as P  # noqa: E402
import pc1000_special as S  # noqa: E402

UTOC = os.path.join(ROOT, "game", "pak", "pc1000_console_win.utoc")
UCAS = os.path.join(ROOT, "game", "pak", "pc1000_console_win.ucas")
STATE = os.path.join(HERE, "..", "_data", "pc1000", "expand-test", "restore.json")
MARKER = b"Player/162114_"


def parse(utoc):
    hsz, entries, nblocks = struct.unpack_from("<III", utoc, 20)
    bt = hsz + entries * 22
    rows = []
    for i in range(nblocks):
        p = bt + i * 12
        v = int.from_bytes(utoc[p:p + 8], "little")
        rows.append((v & ((1 << 40) - 1), (v >> 40) & ((1 << 24) - 1),
                     struct.unpack_from("<I", utoc, p + 8)[0] & 0xFFFFFF))
    return bt, rows, entries


def read_block(off, clen):
    with open(UCAS, "rb") as f:
        f.seek(off)
        raw = f.read((clen + 15) // 16 * 16)
    return zlib.decompress(S.aes(raw, False)[:clen])


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    img_path = sys.argv[1]
    apply = "--apply" in sys.argv
    if not os.path.exists(STATE):
        raise SystemExit("没有 expand-test/restore.json：先跑 expand_test.py --apply")

    utoc = bytearray(open(UTOC, "rb").read())
    bt, rows, entries = parse(utoc)
    hit = None
    for i, (off, clen, ulen) in enumerate(rows):
        if ulen != 33527:
            continue
        try:
            d = read_block(off, clen)
        except Exception:
            continue
        if MARKER in d:
            hit, payload_old = i, d
            break
    if hit is None:
        raise SystemExit("没定位到 162114 的块")
    off, clen, ulen = rows[hit]

    hb = len(utoc) - (entries - 1) * 33
    old_sha = hashlib.sha1(payload_old).digest()
    slot = None
    for i in range(entries - 1):
        if utoc[hb + i * 33:hb + i * 33 + 20] == old_sha:
            slot = i
            break
    if slot is None:
        raise SystemExit("没找到哈希槽（不猜）")

    w, h = struct.unpack_from("<II", payload_old, len(payload_old) - 24)
    n = w * h
    hdr, tail = payload_old[:-n - 24], payload_old[-24:]
    src = Image.open(img_path).convert("RGBA")
    print("源图 %s %s -> 目标 %dx%d，预算 %d 字节" % (os.path.basename(img_path), src.size, w, h, clen))
    src = src.resize((w, h), Image.LANCZOS)
    bc3 = P.encode_bc3(src, flat_threshold=0)
    newp = hdr + bc3 + tail
    z = S.zbest(newp)
    print("载荷 %d → 压缩 %d（预算 %d，占用 %.0f%%）" % (len(newp), len(z), clen, 100.0 * len(z) / clen))
    if len(z) > clen:
        raise SystemExit("压缩后超预算，拒绝写")
    if not apply:
        print("（dry-run，加 --apply 才写）")
        return

    raw = S.aes(z + b"\0" * ((16 - len(z) % 16) % 16), True)[:clen]
    with open(UCAS, "r+b") as f:
        f.seek(off)
        f.write(raw)
    utoc[hb + slot * 33:hb + slot * 33 + 20] = hashlib.sha1(newp).digest()
    open(UTOC, "wb").write(utoc)

    back = read_block(off, clen)
    print("回读校验:", "OK" if back == newp else "失败", "| 哈希槽", slot)


if __name__ == "__main__":
    main()
