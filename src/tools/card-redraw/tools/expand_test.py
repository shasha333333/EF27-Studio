"""最小验证：证明"块预算可以放大"——把一张卡的块压缩后长度(clen)放大，
把新密文追加到 ucas 末尾并改块表偏移，其它一律不动。

    python -B expand_test.py             # 只打印计划
    python -B expand_test.py --apply     # 执行（会写 utoc + 追加 ucas）

还原：同目录 还原.py（把 utoc 备份拷回、ucas 截断回原长度）。
"""

import hashlib
import json
import os
import shutil
import struct
import sys
import time
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
STUDIO = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
import pc1000_special as _S
ROOT = _S.ROOT
sys.path.insert(0, HERE)
import pc1000_special as S  # noqa: E402  (aes / 路径常量)

UTOC = os.path.join(ROOT, "game", "pak", "pc1000_console_win.utoc")
UCAS = os.path.join(ROOT, "game", "pak", "pc1000_console_win.ucas")
PAYLOAD = os.path.join(HERE, "pc1000-tmp", "162114_.uasset")
STATE_DIR = os.path.join(HERE, "..", "_data", "pc1000", "expand-test")
STATE = os.path.join(STATE_DIR, "restore.json")


def parse_blocks(utoc):
    hsz, entries, nblocks = struct.unpack_from("<III", utoc, 20)
    bt = hsz + entries * 22
    out = []
    for i in range(nblocks):
        p = bt + i * 12
        v = int.from_bytes(utoc[p:p + 8], "little")
        ulen = struct.unpack_from("<I", utoc, p + 8)[0] & 0xFFFFFF
        out.append((v & ((1 << 40) - 1), (v >> 40) & ((1 << 24) - 1), ulen))
    return bt, out


def read_block(ucas, off, clen, ulen):
    with open(ucas, "rb") as f:
        f.seek(off)
        raw = f.read((clen + 15) // 16 * 16)
    return zlib.decompress(S.aes(raw, False)[:clen])


def main():
    apply = "--apply" in sys.argv
    payload = open(PAYLOAD, "rb").read()
    want = hashlib.sha256(payload).hexdigest()
    utoc = bytearray(open(UTOC, "rb").read())
    bt, rows = parse_blocks(utoc)
    ucas_size = os.path.getsize(UCAS)

    print("载荷 %d 字节 sha256=%s…" % (len(payload), want[:16]))
    print("utoc 块 %d 条，ucas %d 字节" % (len(rows), ucas_size))

    # 按包内路径串定位（本地副本可能是 retoc 归一化过的，不能靠 SHA 全等）
    marker = b"Player/162114_"
    hit = None
    t0 = time.time()
    for i, (off, clen, ulen) in enumerate(rows):
        if ulen != len(payload):
            continue
        try:
            d = read_block(UCAS, off, clen, ulen)
        except Exception:
            continue
        if marker in d:
            hit = i
            payload = d
            want = hashlib.sha256(d).hexdigest()
            break
    print("定位块 %s（%d 个等长候选，用时 %.1fs）" % (hit, sum(1 for r in rows if r[2] == len(payload)), time.time() - t0))
    if hit is None:
        raise SystemExit("没找到该块（不猜）")

    off0, clen0, ulen0 = rows[hit]
    z2 = zlib.compress(payload, 0)  # level 0 = stored，等效"预算无限"
    while len(z2) % 16:
        z2 += b"\0"
    clen1 = len(z2)
    off1 = ucas_size + (-ucas_size) % 16
    print("块 %d: off %d->%d  clen %d->%d  ulen %d(不变)  预算 x%.2f"
          % (hit, off0, off1, clen0, clen1, ulen0, clen1 / clen0))
    if not apply:
        print("（dry-run，加 --apply 才写）")
        return
    if os.path.exists(STATE):
        raise SystemExit("已有未还原的测试状态：%s（先跑 还原.py）" % STATE)

    os.makedirs(STATE_DIR, exist_ok=True)
    bkp_utoc = os.path.join(STATE_DIR, "pc1000.utoc.bak")
    shutil.copy2(UTOC, bkp_utoc)
    open(os.path.join(STATE_DIR, "original_payload.bin"), "wb").write(payload)

    with open(UCAS, "ab") as f:
        f.write(b"\0" * (off1 - ucas_size))
        f.write(S.aes(z2, True)[:clen1])

    p = bt + hit * 12
    utoc[p:p + 8] = (off1 | (clen1 << 40)).to_bytes(8, "little")
    utoc[p + 8:p + 12] = struct.pack("<I", ulen0 | (1 << 24))
    open(UTOC, "wb").write(utoc)

    back = read_block(UCAS, off1, clen1, ulen0)
    print("回读校验:", "OK" if hashlib.sha256(back).hexdigest() == want else "失败")
    json.dump({"utoc_backup": bkp_utoc, "ucas_orig_size": ucas_size, "block": hit,
               "entry": (off0 | (clen0 << 40)).to_bytes(8, "little").hex(),
               "bt": bt, "card": "162114_", "at": time.strftime("%Y-%m-%d %H:%M:%S")},
              open(STATE, "w"), ensure_ascii=False, indent=1)
    print("状态写入", STATE, "→ 还原用 还原.py")


if __name__ == "__main__":
    main()
