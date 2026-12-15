"""特殊卡卡面替换（pc1000 Variation2022，PF_BC7，原地改像素）。

支持 `<卡号>_`（180×180）与 `<卡号>_l`（240×340）。
做法：retoc 取当前载荷 → 长度筛 + SHA-256 定位块（可能多块）→ 只替换像素区（BC7 编码，含质量阶梯）
→ 每块重压缩 ≤ 原 clen → AES 写回原偏移 → 同步 utoc 尾部 SHA1 槽。

用法：
  python -B work\\ef27-card-tool\\pc1000_special.py 89138288270047 我的图.png              # 预览（默认 _）
  python -B work\\ef27-card-tool\\pc1000_special.py 89138288270047 我的图.png --variant _l  # 详情大图
  python -B work\\ef27-card-tool\\pc1000_special.py ... --apply                          # 写入
约束：不改容器长度、不改块偏移；写入前自动备份 + 生成 restore.py。
"""
import hashlib, os, re, shutil, struct, subprocess, sys, time, zlib
from PIL import Image, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
STUDIO = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))


def _game_root():
    for name in ("EF27_CARD_REDRAW_ROOT", "EF27_GAME_ROOT"):
        raw = (os.environ.get(name) or "").strip().strip('"')
        if raw:
            return raw
    try:
        raw = open(os.path.join(STUDIO, "root-path.txt"), encoding="utf-8").read().strip().strip('"')
    except OSError:
        raw = ""
    if raw:
        return raw
    raise SystemExit("找不到游戏根目录：设置 EF27_GAME_ROOT 或在 Studio 根目录写 root-path.txt")


ROOT = _game_root()
GAME = os.path.join(ROOT, "game", "pak")
UTOC = os.path.join(GAME, "pc1000_console_win.utoc")
UCAS = os.path.join(GAME, "pc1000_console_win.ucas")
PATHS = os.path.join(os.path.dirname(__file__), "..", "_data", "pc1000", "pc1000-paths.txt")
RETOC = os.path.join(STUDIO, "src", "shared", "base", "bin", "retoc", "retoc.exe")
WORK = os.path.join(HERE, "..", "_data", "pc1000", "pc1000-tmp")
BKP_ROOT = os.path.join(os.path.dirname(__file__), "..", "_data", "pc1000", "backups")

W4 = [0, 4, 9, 13, 17, 21, 26, 30, 34, 38, 43, 47, 51, 55, 60, 64]


def load_key():
    txt = open(os.path.join(STUDIO, ".dsh", "skills", "ef27-growth-modding", "SKILL.md"), encoding="utf-8").read()
    return bytes.fromhex(re.search(r"(?i)0x([0-9a-f]{64})", txt).group(1))


def aes(data, encrypt):
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    pad = data + b"\0" * ((16 - len(data) % 16) % 16)
    c = Cipher(algorithms.AES(load_key()), modes.ECB())
    return (c.encryptor() if encrypt else c.decryptor()).update(pad)


# ---------------- BC7 mode 6 ----------------
class BW:
    def __init__(self):
        self.bits = []

    def put(self, value, n):
        for i in range(n):
            self.bits.append((value >> i) & 1)

    def bytes(self):
        assert len(self.bits) == 128, len(self.bits)
        out = bytearray(16)
        for i, b in enumerate(self.bits):
            if b:
                out[i // 8] |= 1 << (i % 8)
        return bytes(out)


def _even(v):
    return max(0, min(254, v & ~1))


def encode_block(px16):
    """mode 6：端点通道主序 R0,R1,G0,G1,B0,B1,A0,A1 + P0,P1 + 16×4 位索引（anchor 3 位）。"""
    hi = [_even(max(p[c] for p in px16)) for c in range(4)]
    lo = [_even(min(p[c] for p in px16)) for c in range(4)]
    if max(hi[c] - lo[c] for c in range(4)) <= 2:
        avg = [_even((hi[c] + lo[c]) // 2) for c in range(4)]
        hi, lo = avg, avg

    def build(h, l):
        e0 = [(h[c] >> 1) << 1 for c in range(4)]
        e1 = [(l[c] >> 1) << 1 for c in range(4)]
        pal = [tuple(((64 - W4[i]) * e0[c] + W4[i] * e1[c] + 32) >> 6 for c in range(4)) for i in range(16)]
        return [min(range(16), key=lambda i: sum((pal[i][c] - p[c]) ** 2 for c in range(4))) for p in px16]

    idxs = build(hi, lo)
    if idxs[0] > 7:
        idxs = build(lo, hi)
        hi, lo = lo, hi
        idxs[0] = min(idxs[0], 7)
    bw = BW()
    bw.put(1 << 6, 7)
    for c in range(4):
        bw.put(hi[c] >> 1, 7)
        bw.put(lo[c] >> 1, 7)
    bw.put(0, 1)
    bw.put(0, 1)
    bw.put(idxs[0], 3)
    for i in range(1, 16):
        bw.put(idxs[i], 4)
    return bw.bytes()


def encode_bc7(img):
    w, h = img.size
    px = img.load()
    out = bytearray()
    for by in range(h // 4):
        for bx in range(w // 4):
            out += encode_block([px[bx * 4 + i % 4, by * 4 + i // 4] for i in range(16)])
    return bytes(out)


def zbest(data):
    out = zlib.compress(data, 9)
    for lvl in (9, 8, 7, 6):
        for st in (zlib.Z_DEFAULT_STRATEGY, zlib.Z_FIXED, zlib.Z_FILTERED):
            co = zlib.compressobj(lvl, zlib.DEFLATED, 15, 9, st)
            cand = co.compress(data) + co.flush()
            if len(cand) < len(out):
                out = cand
    return out


# ---------------- 容器 ----------------
def fetch_payload(card, variant):
    os.makedirs(WORK, exist_ok=True)
    out = os.path.join(WORK, "%s%s.uasset" % (card, variant))
    if os.path.exists(out):
        os.remove(out)
    chunk = None
    for ln in open(PATHS, encoding="utf-8", errors="replace"):
        p = ln.split()
        if len(p) >= 4 and p[3].endswith("/Variation2022/%s%s.uasset" % (card, variant)):
            chunk = p[1]
            break
    if not chunk:
        raise SystemExit("路径表里没有该资源（确认卡号/变体）")
    subprocess.run([RETOC, "--aes-key", load_key().hex(), "get", UTOC, chunk, out], capture_output=True)
    if not os.path.exists(out):
        raise SystemExit("retoc 导出失败")
    return open(out, "rb").read()


def load_toc():
    utoc = bytearray(open(UTOC, "rb").read())
    hsz, entries, nblocks = struct.unpack_from("<III", utoc, 20)
    bt = hsz + entries * 22
    hb = len(utoc) - (entries - 1) * 33
    rows = []
    for i in range(nblocks):
        p = bt + i * 12
        v = int.from_bytes(utoc[p:p + 8], "little")
        rows.append((v & ((1 << 40) - 1), (v >> 40) & ((1 << 24) - 1), struct.unpack_from("<I", utoc, p + 8)[0] & 0xFFFFFF))
    return utoc, rows, hb, entries, bt


def locate(rows, payload):
    want = hashlib.sha256(payload).hexdigest()
    ucas = open(UCAS, "rb")
    n = len(payload)
    # 先在单块里找（快路径）
    for i, (off, clen, ulen) in enumerate(rows):
        if ulen != n:
            continue
        ucas.seek(off)
        try:
            if hashlib.sha256(zlib.decompress(aes(ucas.read((clen + 15) // 16 * 16), False)[:clen])).hexdigest() == want:
                return [(i, off, clen, ulen)]
        except Exception:
            pass
    # 多块：从每个起点累计 ulen 直到 >= n
    for i in range(len(rows)):
        acc, j = 0, i
        while j < len(rows) and acc < n:
            acc += rows[j][2]
            j += 1
        if acc != n:
            continue
        parts = []
        for k in range(i, j):
            off, clen, ulen = rows[k]
            ucas.seek(off)
            try:
                parts.append(zlib.decompress(aes(ucas.read((clen + 15) // 16 * 16), False)[:clen]))
            except Exception:
                parts = []
                break
        if parts and hashlib.sha256(b"".join(parts)).hexdigest() == want:
            return [(k, rows[k][0], rows[k][1], rows[k][2]) for k in range(i, j)]
    return []


def build_payload(pay, img):
    w, h = struct.unpack_from("<II", pay, len(pay) - 24)
    n = w * h
    hdr, tail = pay[:-n - 24], pay[-24:]
    if img.size != (w, h):
        img = img.resize((w, h), Image.LANCZOS)
    return hdr + encode_bc7(img) + tail


def main():
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    card, img_path = sys.argv[1], sys.argv[2]
    variant = "_"
    for a in sys.argv[1:]:
        if a.startswith("--variant"):
            variant = a.split("=", 1)[1] if "=" in a else variant
    if "--variant" in sys.argv:
        variant = sys.argv[sys.argv.index("--variant") + 1]
    apply_mode = "--apply" in sys.argv

    pay = fetch_payload(card, variant)
    utoc, rows, hb, entries, bt0 = load_toc()
    blocks = locate(rows, pay)
    if not blocks:
        raise SystemExit("块定位失败（不猜块号）")
    print("载荷 %d 字节，块 %s" % (len(pay), [(b[0], b[2], b[3]) for b in blocks]))

    src = Image.open(img_path).convert("RGBA")
    total = len(pay)
    budgets = [b[2] for b in blocks]
    nblk = len(blocks)

    def set_ulen(utoc, idx, ulen):
        utoc[bt0 + idx * 12 + 8:bt0 + idx * 12 + 12] = struct.pack("<I", (ulen & 0xFFFFFF) | (1 << 24))

    def try_fit(im):
        """返回 (新载荷, 各块压缩结果, 各块 ulen)。多块时搜索切分点：ulen 可自由分配，只需总和不变。"""
        newp = build_payload(pay, im)
        if nblk == 1:
            z = zbest(newp)
            return newp, [z], [total]
        # 每块 ulen 不能超过容器块大小 65,536，切分点只能在这个范围内
        lo = max(1024, total - 65536)
        hi = min(65536, total - 256)
        cands = list(range(hi, lo - 1, -4096))
        best = None
        for s in cands:
            if not (1024 <= s <= total - 256):
                continue
            z1 = zbest(newp[:s])
            z2 = zbest(newp[s:])
            if len(z1) <= budgets[0] and len(z2) <= budgets[1]:
                return newp, [z1, z2], [s, total - s]
            score = len(z1) + len(z2)
            if best is None or score < best[0]:
                best = (score, newp, [z1, z2], [s, total - s])
        return best[1], best[2], best[3]

    newp, zs, ulens = try_fit(src)
    ok = all(len(z) <= b for z, b in zip(zs, budgets))
    print("初版 压缩 %s / 预算 %s  ulen %s  %s" % ([len(z) for z in zs], budgets, ulens, "OK" if ok else "超预算"))
    if not ok:
        alpha = src.split()[3]
        for colors, blur in ((128, 0.0), (64, 0.3), (32, 0.6), (16, 0.9), (8, 1.2), (8, 2.0), (4, 2.5)):
            rgb = src.convert("RGB").quantize(colors=colors).convert("RGB")
            if blur:
                rgb = rgb.filter(ImageFilter.GaussianBlur(blur))
            im = rgb.convert("RGBA")
            im.putalpha(alpha)
            np2, z2, ul2 = try_fit(im)
            good = all(len(z) <= b for z, b in zip(z2, budgets))
            print("  colors=%d blur=%.1f -> %s ulen %s %s" % (colors, blur, [len(z) for z in z2], ul2, "OK" if good else ""))
            if good:
                newp, zs, ulens, src = np2, z2, ul2, im
                break
        else:
            # 强制模式：降色 + 降分辨率 + 底部压平，逐档加码直到塞进预算
            from PIL import ImageDraw
            alpha = src.split()[3]
            got = None
            for frac in (0.20, 0.25, 0.30, 0.35, 0.40, 0.45, 0.50):
                for colors, blur, ds in ((16, 0.5, 0), (8, 1.0, 0), (4, 1.5, 0), (8, 1.0, 120), (4, 1.5, 90)):
                    im = src.convert("RGB").quantize(colors=colors).convert("RGB")
                    if blur:
                        im = im.filter(ImageFilter.GaussianBlur(blur))
                    if ds:
                        im = im.resize((ds, int(ds * src.height / src.width)), Image.LANCZOS).resize(src.size, Image.BICUBIC)
                    im = im.convert("RGBA")
                    im.putalpha(alpha)
                    n = int(im.height * frac)
                    band = im.crop((0, max(0, im.height - n - 1), im.width, max(1, im.height - n))).resize((1, 1), Image.LANCZOS).getpixel((0, 0))
                    d = ImageDraw.Draw(im)
                    d.rectangle([0, im.height - n, im.width, im.height], fill=band)
                    np2, z2, ul2 = try_fit(im)
                    good = all(len(z) <= b for z, b in zip(z2, budgets))
                    print("  强压 colors=%d ds=%d 底部%.0f%% -> %s %s" % (colors, ds, frac * 100, [len(z) for z in z2], "OK" if good else ""))
                    if good:
                        got = (np2, z2, ul2, im)
                        break
                if got:
                    break
            if not got:
                raise SystemExit("压不进预算：这张卡两块都太紧，硬写会写坏，先不写")
            newp, zs, ulens, src = got
            src.save(os.path.join(WORK, "preview_%s%s.png" % (card, variant)))
            print("预览 -> %s" % os.path.join(WORK, "preview_%s%s.png" % (card, variant)))

    slot = -1
    for k in range(entries - 1):
        if utoc[hb + k * 33: hb + k * 33 + 20] == hashlib.sha1(pay).digest():
            slot = k
            break
    print("SHA1 槽", slot)
    if slot < 0:
        raise SystemExit("找不到 SHA1 槽")
    if not apply_mode:
        print("PREVIEW ONLY（加 --apply 写入）")
        return 0

    bdir = os.path.join(BKP_ROOT, "pc1000special-%s%s-%s" % (card, variant, time.strftime("%Y%m%d-%H%M%S")))
    os.makedirs(bdir, exist_ok=True)
    shutil.copy2(UTOC, os.path.join(bdir, "pc1000_console_win.utoc"))
    ucas = open(UCAS, "rb")
    with open(os.path.join(bdir, "blocks.bin"), "wb") as f:
        for idx, off, clen, ulen in blocks:
            size = (clen + 15) // 16 * 16
            ucas.seek(off)
            f.write(struct.pack("<IIII", idx, off, clen, size))
            f.write(ucas.read(size))
    with open(os.path.join(bdir, "restore.py"), "w", encoding="utf-8") as f:
        f.write("import os, shutil, struct\n")
        f.write("R = os.path.abspath(os.path.join(os.path.dirname(__file__), '..','..','..','..'))\n")
        f.write("d = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'blocks.bin'), 'rb').read()\n")
        f.write("pos = 0\n")
        f.write("u = open(os.path.join(R,'game','pak','pc1000_console_win.ucas'),'r+b')\n")
        f.write("while pos < len(d):\n")
        f.write("    idx, off, clen, size = struct.unpack_from('<IIII', d, pos); pos += 16\n")
        f.write("    u.seek(off); u.write(d[pos:pos+size]); pos += size\n")
        f.write("u.close()\n")
        f.write("shutil.copy2(os.path.join(os.path.dirname(os.path.abspath(__file__)),'pc1000_console_win.utoc'), os.path.join(R,'game','pak','pc1000_console_win.utoc'))\n")
        f.write("print('restored')\n")
    print("备份 ->", bdir)

    with open(UCAS, "r+b") as u:
        for (idx, off, clen, ulen), z, new_ulen in zip(blocks, zs, ulens):
            size = (clen + 15) // 16 * 16
            u.seek(off)
            u.write(aes(z + b"\0" * (clen - len(z)), True)[:size])
            set_ulen(utoc, idx, new_ulen)
    utoc[hb + slot * 33: hb + slot * 33 + 20] = hashlib.sha1(newp).digest()
    open(UTOC, "wb").write(utoc)
    print("已写入 %d 块 / SHA1 槽 %d。重启游戏生效" % (len(blocks), slot))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
