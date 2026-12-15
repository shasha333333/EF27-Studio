"""把一张卡的贴图块**原样**写回指定的原始包（不重编码像素）——单块、多块都支持。

用法：
  python -B work\\ef27-card-tool\\restore_package.py <球员号> <原始包.uasset> [--current 当前包] [--blocks 块号,块号] [--apply]

- 单块 chunk（普卡 `_` 180×180）：不写 --blocks，按当前载荷哈希定位块。
- 多块 chunk（特殊卡 `_l`）：写 --blocks（块号从 utoc 块表/备份里的 blocks.bin 拿），按每块 ulen 切分原始包。
- --current：当前容器里该 chunk 的载荷（没有就地用 retoc 取，需要 pc1000-tmp 可写）。

写入前备份 utoc + 原密文块（blocks.bin，格式与旧 restore.py 一致），并生成一键还原脚本。
"""
import hashlib
import os
import shutil
import struct
import subprocess
import sys
import time
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pc1000_portrait as base  # noqa: E402


def table(utoc):
    hsz, entries, nblocks = struct.unpack_from("<III", utoc, 20)
    bt = hsz + entries * 22
    rows = []
    for i in range(nblocks):
        p = bt + i * 12
        v = int.from_bytes(utoc[p:p + 8], "little")
        rows.append((v & ((1 << 40) - 1), (v >> 40) & ((1 << 24) - 1),
                     struct.unpack_from("<I", utoc, p + 8)[0] & 0xFFFFFF))
    return entries, nblocks, rows


def main():
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    pid, pkg_path = sys.argv[1], sys.argv[2]
    apply_mode = "--apply" in sys.argv
    argv = sys.argv
    current = open(argv[argv.index("--current") + 1], "rb").read() if "--current" in argv else base.fetch_current(pid)
    new = open(pkg_path, "rb").read()
    blocks = [int(x) for x in argv[argv.index("--blocks") + 1].split(",")] if "--blocks" in argv else None
    if hashlib.sha256(new).hexdigest() == hashlib.sha256(current).hexdigest():
        raise SystemExit("目标包与当前内容相同，不需要还原")

    utoc = bytearray(open(base.UTOC, "rb").read())
    entries, nblocks, rows = table(utoc)
    hb = len(utoc) - (entries - 1) * 33

    if blocks:
        ulens = [rows[b][2] for b in blocks]
        if sum(ulens) != len(new):
            raise SystemExit("块 ulen 合计 %d ≠ 原始包 %d" % (sum(ulens), len(new)))
        pieces, pos = [], 0
        for ulen in ulens:
            pieces.append(new[pos:pos + ulen])
            pos += ulen
        plans = [(b, rows[b][0], rows[b][1], piece) for b, piece in zip(blocks, pieces)]
    else:
        want = hashlib.sha256(current).hexdigest()
        hits = []
        with open(base.UCAS, "rb") as ucas:
            for i, (off, clen, ulen) in enumerate(rows):
                if ulen != len(current):
                    continue
                ucas.seek(off)
                try:
                    out = zlib.decompress(base.aes(ucas.read((clen + 15) // 16 * 16), False)[:clen])
                except Exception:
                    continue
                if hashlib.sha256(out).hexdigest() == want:
                    hits.append((i, off, clen))
        print("块定位（长度+哈希唯一命中）:", hits)
        if len(hits) != 1:
            raise SystemExit("定位不唯一，用 --blocks 指定块号")
        idx, off, clen = hits[0]
        if ulen_of(rows, idx) != len(new):
            raise SystemExit("目标包长度与块 ulen 不一致")
        plans = [(idx, off, clen, new)]

    slot = -1
    for k in range(entries - 1):
        if utoc[hb + k * 33:hb + k * 33 + 20] == hashlib.sha1(current).digest():
            slot = k
            break
    if slot < 0:
        raise SystemExit("找不到当前载荷的 SHA1 槽")

    compressed = []
    for b, off, clen, piece in plans:
        z = base.zbest(piece)
        print("块 %-7d 偏移 %-12d 预算 %-6d 重压缩 %-6d %s"
              % (b, off, clen, len(z), "OK" if len(z) <= clen else "超预算"))
        if len(z) > clen:
            raise SystemExit("压不进原预算，停止")
        compressed.append((b, off, clen, piece, z))
    if not apply_mode:
        print("预览到 SHA1 槽 %d；PREVIEW ONLY（加 --apply 写入）" % slot)
        return 0

    bdir = os.path.join(base.BKP_ROOT, "restorepkg-%s-%s" % (pid, time.strftime("%Y%m%d-%H%M%S")))
    os.makedirs(bdir, exist_ok=True)
    shutil.copy2(base.UTOC, os.path.join(bdir, "pc1000_console_win.utoc"))
    blob = bytearray()
    with open(base.UCAS, "rb") as ucas:
        for b, off, clen, piece, z in compressed:
            size = (clen + 15) // 16 * 16
            ucas.seek(off)
            blob += struct.pack("<IIII", b, off, clen, size) + ucas.read(size)
    open(os.path.join(bdir, "blocks.bin"), "wb").write(bytes(blob))
    open(os.path.join(bdir, "restore.py"), "w", encoding="utf-8").write(
        "import os, shutil, struct\n"
        "R = os.path.abspath(os.path.join(os.path.dirname(__file__), '..','..','..','..'))\n"
        "d = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'blocks.bin'), 'rb').read()\n"
        "pos = 0\n"
        "u = open(os.path.join(R,'game','pak','pc1000_console_win.ucas'),'r+b')\n"
        "while pos < len(d):\n"
        "    idx, off, clen, size = struct.unpack_from('<IIII', d, pos); pos += 16\n"
        "    u.seek(off); u.write(d[pos:pos+size]); pos += size\n"
        "u.close()\n"
        "shutil.copy2(os.path.join(os.path.dirname(os.path.abspath(__file__)),'pc1000_console_win.utoc'), os.path.join(R,'game','pak','pc1000_console_win.utoc'))\n"
        "print('restored')\n")
    print("备份 ->", bdir)

    with open(base.UCAS, "r+b") as u:
        for b, off, clen, piece, z in compressed:
            size = (clen + 15) // 16 * 16
            u.seek(off)
            u.write(base.aes(z + b"\0" * (clen - len(z)), True)[:size])
    utoc[hb + slot * 33:hb + slot * 33 + 20] = hashlib.sha1(new).digest()
    open(base.UTOC, "wb").write(utoc)
    print("已写入 %d 个块 / SHA1 槽 %d" % (len(compressed), slot))

    check = os.path.join(base.WORK, "restore_check_%s.uasset" % pid)
    if os.path.exists(check):
        os.remove(check)
    subprocess.run([base.RETOC, "--aes-key", base.load_key().hex(), "get",
                    base.UTOC, _chunk_of(pid, blocks) or "", check], capture_output=True)
    got = open(check, "rb").read() if os.path.exists(check) else b""
    ok = hashlib.sha256(got).hexdigest() == hashlib.sha256(new).hexdigest()
    print("回读校验：", "一致" if ok else "不一致（检查 retoc 输出）")
    return 0 if ok else 1


def ulen_of(rows, idx):
    return rows[idx][2]


def _chunk_of(pid, blocks=None):
    """从路径表找 chunk id（多块时按块号反查不可行，退回按路径）。"""
    with open(base.PATHS, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            parts = line.split()
            if len(parts) < 4:
                continue
            if blocks and "_l.uasset" in parts[3] and parts[3].endswith("/%s_l.uasset" % pid):
                return parts[1]
            if not blocks and parts[3].endswith("/%s_.uasset" % pid) and "Variation2022" not in parts[3]:
                return parts[1]
    return None


if __name__ == "__main__":
    raise SystemExit(main())
