"""普卡卡面替换（pc1000，原地改像素）。

只支持普卡：资源 `Thumbnail/Player/<球员号>_.uasset`（180×180，PF_DXT5）。
做法：定位块（长度筛 + SHA-256 确认）→ 只替换 32,400 字节像素区（头 1,103 + 像素 + 24 字节尾）
→ 重压缩 ≤ 原 clen → AES-256-ECB 补齐clen → 写回原偏移 → 同步 utoc 尾部 SHA1 槽。

用法：
  python -B work\\ef27-card-tool\\pc1000_portrait.py 162114 我的图.png          # 预览
  python -B work\\ef27-card-tool\\pc1000_portrait.py 162114 我的图.png --apply  # 写入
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


# ---------------- 密钥 / AES ----------------
def load_key():
    txt = open(os.path.join(STUDIO, ".dsh", "skills", "ef27-growth-modding", "SKILL.md"), encoding="utf-8").read()
    return bytes.fromhex(re.search(r"(?i)0x([0-9a-f]{64})", txt).group(1))


def aes(data, encrypt):
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    pad = data + b"\0" * ((16 - len(data) % 16) % 16)
    c = Cipher(algorithms.AES(load_key()), modes.ECB())
    return (c.encryptor() if encrypt else c.decryptor()).update(pad)


# ---------------- DXT5(BC3) ----------------
def _rgb565(c):
    return ((c[0] >> 3) << 11) | ((c[1] >> 2) << 5) | (c[2] >> 3)


def _un565(v):
    return (((v >> 11) & 31) << 3, ((v >> 5) & 63) << 2, (v & 31) << 3)


def decode_bc3(data, w, h):
    img = Image.new("RGBA", (w, h))
    px = img.load()
    bw = w // 4
    for by in range(h // 4):
        for bx in range(bw):
            o = (by * bw + bx) * 16
            a0, a1 = data[o], data[o + 1]
            bits = int.from_bytes(data[o + 2:o + 8], "little")
            al = ([a0, a1] + [((7 - i) * a0 + i * a1) // 7 for i in range(1, 7)]) if a0 > a1 \
                else ([a0, a1] + [((5 - i) * a0 + i * a1) // 5 for i in range(1, 5)] + [0, 255])
            c0 = data[o + 8] | (data[o + 9] << 8)
            c1 = data[o + 10] | (data[o + 11] << 8)
            ib = int.from_bytes(data[o + 12:o + 16], "little")
            p0, p1 = _un565(c0), _un565(c1)
            cols = ([p0, p1, tuple((2 * p0[k] + p1[k]) // 3 for k in range(3)), tuple((p0[k] + 2 * p1[k]) // 3 for k in range(3))]
                    if c0 > c1 else [p0, p1, tuple((p0[k] + p1[k]) // 2 for k in range(3)), (0, 0, 0)])
            for i in range(16):
                x, y = bx * 4 + i % 4, by * 4 + i // 4
                c = cols[(ib >> (2 * i)) & 3]
                px[x, y] = (c[0], c[1], c[2], al[(bits >> (3 * i)) & 7])
    return img


def encode_bc3(img, flat_threshold=18):
    w, h = img.size
    px = img.load()
    out = bytearray(w * h)
    for by in range(h // 4):
        for bx in range(w // 4):
            o = (by * (w // 4) + bx) * 16
            flat = [px[bx * 4 + i % 4, by * 4 + i // 4] for i in range(16)]

            # 平坦块：块内各通道差值都小 → 整块同色同 alpha（熵极低，zlib 压得动）
            rng = max(max(p[c] for p in flat) - min(p[c] for p in flat) for c in range(4))
            if rng <= flat_threshold:
                avg = tuple(sum(p[c] for p in flat) // len(flat) for c in range(4))
                cv = _rgb565(avg)
                out[o] = out[o + 1] = avg[3]
                out[o + 2:o + 8] = b"\0" * 6
                out[o + 8] = cv & 0xFF
                out[o + 9] = cv >> 8
                out[o + 10] = cv & 0xFF
                out[o + 11] = cv >> 8
                out[o + 12:o + 16] = b"\0" * 4
                continue

            amax = max(p[3] for p in flat)
            amin = min(p[3] for p in flat)
            if amax == amin:
                out[o] = out[o + 1] = amax
                ab = 0
            else:
                out[o], out[o + 1] = amax, amin
                al = [amax, amin] + [((7 - i) * amax + i * amin) // 7 for i in range(1, 7)]
                ab = 0
                for i, p in enumerate(flat):
                    ab |= min(range(8), key=lambda k: abs(al[k] - p[3])) << (3 * i)
            out[o + 2:o + 8] = ab.to_bytes(6, "little")
            rmax = max(p[0] for p in flat)
            gmax = max(p[1] for p in flat)
            bmax = max(p[2] for p in flat)
            rmin = min(p[0] for p in flat)
            gmin = min(p[1] for p in flat)
            bmin = min(p[2] for p in flat)
            c0, c1 = _rgb565((rmax, gmax, bmax)), _rgb565((rmin, gmin, bmin))
            if c0 < c1:
                c0, c1 = c1, c0
            p0, p1 = _un565(c0), _un565(c1)
            cols = [p0, p1, tuple((2 * p0[k] + p1[k]) // 3 for k in range(3)), tuple((p0[k] + 2 * p1[k]) // 3 for k in range(3))]
            out[o + 8] = c0 & 0xFF
            out[o + 9] = c0 >> 8
            out[o + 10] = c1 & 0xFF
            out[o + 11] = c1 >> 8
            ib = 0
            for i, p in enumerate(flat):
                ib |= min(range(4), key=lambda k: sum((cols[k][j] - p[j]) ** 2 for j in range(3))) << (2 * i)
            out[o + 12:o + 16] = ib.to_bytes(4, "little")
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


# ---------------- 主流程 ----------------
def fetch_current(pid):
    """用 retoc 取出该普卡当前的 uasset 载荷。"""
    os.makedirs(WORK, exist_ok=True)
    out = os.path.join(WORK, "%s_.uasset" % pid)
    if os.path.exists(out):
        os.remove(out)
    chunk = None
    if os.path.exists(PATHS):
        for ln in open(PATHS, encoding="utf-8", errors="replace"):
            p = ln.split()
            if len(p) >= 4 and p[3].endswith("/%s_.uasset" % pid) and "Variation2022" not in p[3]:
                chunk = p[1]
                break
    if not chunk:
        raise SystemExit("路径表里没有 %s_.uasset（只支持普卡）" % pid)
    subprocess.run([RETOC, "--aes-key", load_key().hex(), "get", UTOC, chunk, out], capture_output=True)
    if not os.path.exists(out):
        raise SystemExit("retoc 导出失败")
    return open(out, "rb").read()


def main():
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    pid, img_path = sys.argv[1], sys.argv[2]
    apply_mode = "--apply" in sys.argv
    pay = fetch_current(pid)
    n = 180 * 180
    if len(pay) < n + 24:
        raise SystemExit("载荷长度异常 %d" % len(pay))
    hdr, px, tail = pay[:-n - 24], pay[-n - 24:-24], pay[-24:]
    w, h = struct.unpack_from("<II", tail, 0)
    if (w, h) != (180, 180):
        raise SystemExit("不是 180x180：%d x %d" % (w, h))
    print("载荷 %d 字节，头 %d，尾 %s" % (len(pay), len(hdr), tail.hex()))

    src = Image.open(img_path).convert("RGBA")
    if src.size != (180, 180):
        src = src.resize((180, 180), Image.LANCZOS)
    enc = encode_bc3(src)
    new = hdr + enc + tail
    assert len(new) == len(pay)

    # 定位块（长度 + SHA-256）
    utoc = bytearray(open(UTOC, "rb").read())
    hsz, entries, nblocks = struct.unpack_from("<III", utoc, 20)
    bt = hsz + entries * 22
    hb = len(utoc) - (entries - 1) * 33
    rows = []
    for i in range(nblocks):
        p = bt + i * 12
        v = int.from_bytes(utoc[p:p + 8], "little")
        rows.append((v & ((1 << 40) - 1), (v >> 40) & ((1 << 24) - 1), struct.unpack_from("<I", utoc, p + 8)[0] & 0xFFFFFF))
    want = hashlib.sha256(pay).hexdigest()
    ucas = open(UCAS, "rb")
    hits = []
    for i, (off, clen, ulen) in enumerate(rows):
        if ulen != len(pay):
            continue
        ucas.seek(off)
        try:
            out = zlib.decompress(aes(ucas.read((clen + 15) // 16 * 16), False)[:clen])
        except Exception:
            continue
        if hashlib.sha256(out).hexdigest() == want:
            hits.append((i, off, clen))
    print("块定位（长度+哈希唯一命中）:", hits)
    if len(hits) != 1:
        raise SystemExit("定位不唯一，停止（不猜块号）")
    idx, off, clen = hits[0]
    slot = -1
    for k in range(entries - 1):
        if utoc[hb + k * 33: hb + k * 33 + 20] == hashlib.sha1(pay).digest():
            slot = k
            break
    print("块 %d 偏移 %d 预算 %d，SHA1 槽 %d" % (idx, off, clen, slot))
    z = zbest(new)
    print("重压缩 %d / 预算 %d  %s" % (len(z), clen, "OK" if len(z) <= clen else "超预算"))
    if len(z) > clen:
        print("超预算，进入质量阶梯（降色 + 轻微模糊）...")
        alpha = src.split()[3]
        picked = None
        for colors, blur, ds in ((128, 0.0, 0), (64, 0.3, 0), (32, 0.6, 0), (16, 0.9, 0), (8, 1.2, 0),
                                 (32, 1.0, 90), (16, 1.4, 64), (8, 1.8, 48)):
            rgb = src.convert("RGB").quantize(colors=colors).convert("RGB")
            if blur:
                rgb = rgb.filter(ImageFilter.GaussianBlur(blur))
            if ds:
                rgb = rgb.resize((ds, ds), Image.LANCZOS).resize((180, 180), Image.BICUBIC)
            cand = rgb.convert("RGBA")
            cand.putalpha(alpha)
            e = encode_bc3(cand)
            n2 = hdr + e + tail
            z2 = zbest(n2)
            print("  colors=%d blur=%.1f ds=%d -> %d %s" % (colors, blur, ds, len(z2), "OK" if len(z2) <= clen else ""))
            if len(z2) <= clen:
                picked = (cand, n2, z2, colors, blur, ds)
                break
        if not picked:
            raise SystemExit("压不进原预算，这张块空间太小，换张卡或换图")
        cand, new, z, colors, blur, ds = picked
        cand.save(os.path.join(WORK, "preview_%s.png" % pid))
        print("采用 colors=%d blur=%.1f ds=%d，预览 %s" % (colors, blur, ds, os.path.join(WORK, "preview_%s.png" % pid)))
    if slot < 0:
        raise SystemExit("找不到 SHA1 槽")
    if len(z) > clen:
        raise SystemExit("压不进原预算，先降低图片复杂度")
    if not apply_mode:
        print("PREVIEW ONLY（加 --apply 写入）")
        return 0

    bdir = os.path.join(BKP_ROOT, "pc1000portrait-%s" % time.strftime("%Y%m%d-%H%M%S"))
    os.makedirs(bdir, exist_ok=True)
    shutil.copy2(UTOC, os.path.join(bdir, "pc1000_console_win.utoc"))
    size = (clen + 15) // 16 * 16
    ucas.seek(off)
    orig = ucas.read(size)
    with open(os.path.join(bdir, "block.bin"), "wb") as f:
        f.write(struct.pack("<III", idx, off, clen))
        f.write(orig)
    with open(os.path.join(bdir, "restore.py"), "w", encoding="utf-8") as f:
        f.write("import os, shutil, struct\n")
        f.write("R = os.path.abspath(os.path.join(os.path.dirname(__file__), '..','..','..','..'))\n")
        f.write("d = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'block.bin'), 'rb').read()\n")
        f.write("idx, off, clen = struct.unpack_from('<III', d, 0)\n")
        f.write("with open(os.path.join(R,'game','pak','pc1000_console_win.ucas'),'r+b') as u:\n    u.seek(off); u.write(d[12:])\n")
        f.write("shutil.copy2(os.path.join(os.path.dirname(os.path.abspath(__file__)),'pc1000_console_win.utoc'), os.path.join(R,'game','pak','pc1000_console_win.utoc'))\n")
        f.write("print('restored')\n")
    print("备份 ->", bdir)

    with open(UCAS, "r+b") as u:
        u.seek(off)
        u.write(aes(z + b"\0" * (clen - len(z)), True)[:size])
    utoc[hb + slot * 33: hb + slot * 33 + 20] = hashlib.sha1(new).digest()
    open(UTOC, "wb").write(utoc)
    print("已写入：块 %d / SHA1 槽 %d。重启游戏生效" % (idx, slot))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
