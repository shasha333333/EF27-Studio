"""官方卡换图质量探针（只读）：把同一张图分别按 BC3（普卡）与 BC7（特殊卡）编码，
再解码回来算 PSNR，回答"同 8bpp 下换 BC7 值不值"。

用法:
    python -B quality_probe.py <图片> [<图片>...]
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np
from PIL import Image

import pc1000_portrait as P
import pc1000_special as S

W4 = S.W4


def decode_bc7_mode6(data, w, h):
    """只解 mode 6（本项目编码器唯一产出的模式），位序与编码器一致：LSB 优先。"""
    out = np.zeros((h, w, 4), np.uint8)
    nblk = (w // 4) * (h // 4)
    for bi in range(nblk):
        blk = data[bi * 16:(bi + 1) * 16]
        bits = [(blk[i >> 3] >> (i & 7)) & 1 for i in range(128)]
        pos = 0

        def take(n):
            nonlocal pos
            v = 0
            for i in range(n):
                v |= bits[pos] << i
                pos += 1
            return v

        # mode 前缀：连续的 0，直到第一个 1
        while take(1) == 0:
            pass
        mode = 6  # 本编码器只写 mode 6
        ep = [take(7) for _ in range(8)]  # R0,R1,G0,G1,B0,B1,A0,A1
        p0, p1 = take(1), take(1)
        e0 = [((ep[c * 2] << 1) | p0) for c in range(4)]
        e1 = [((ep[c * 2 + 1] << 1) | p1) for c in range(4)]
        idx = [take(3)] + [take(4) for _ in range(15)]
        by, bx = divmod(bi, w // 4)
        for i in range(16):
            r, c = divmod(i, 4)
            for ch in range(4):
                y, x = by * 4 + r, bx * 4 + c
                out[y, x, ch] = ((64 - W4[idx[i]]) * e0[ch] + W4[idx[i]] * e1[ch] + 32) >> 6
    return out


def psnr(a, b, alpha=False):
    a = a.astype(np.float64)
    b = b.astype(np.float64)
    if not alpha:
        a, b = a[..., :3], b[..., :3]
    mse = float(((a - b) ** 2).mean())
    if mse <= 1e-12:
        return 99.0
    return 10.0 * np.log10(255.0 * 255.0 / mse)


def main():
    paths = sys.argv[1:]
    if not paths:
        raise SystemExit(__doc__)
    for p in paths:
        src = Image.open(p).convert("RGBA").resize((180, 180), Image.LANCZOS)
        ref = np.asarray(src, np.uint8)

        bc3 = P.encode_bc3(src, flat_threshold=0)  # 满预算基线：不做平坦块合并
        d3 = P.decode_bc3(bc3, 180, 180)
        if isinstance(d3, Image.Image):
            d3 = np.asarray(d3.convert("RGBA"), np.uint8)

        bc7 = S.encode_bc7(src)
        d7 = decode_bc7_mode6(bc7, 180, 180)

        print("%-14s BC3 %5.2f dB | BC7 %5.2f dB | 差值 +%4.2f dB"
              % (os.path.basename(p), psnr(ref, d3), psnr(ref, d7), psnr(ref, d7) - psnr(ref, d3)))


if __name__ == "__main__":
    main()
