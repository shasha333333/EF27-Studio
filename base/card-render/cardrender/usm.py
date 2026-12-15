# -*- coding: utf-8 -*-
"""USM（CRID / Sofdec Prime）去封装 + 解码成帧 —— 给预览页做动态背景用。

实测结构（2026-11-28，`data\\client\\movies\\ucl-intro.usm`）：
  - 文件头 `CRID`（0x20 字节），随后是 `CRIUSF_DIR_STREAM` 目录/表
  - 数据按 `@SFV`（视频）/`@SFA`（音频）分块；每块 = `id`(4) + `size`(4) + 24 字节子头 + 数据(`size-24`)
    → 数据起点 = off+32，下一块 = off+8+size（首块是元数据，数据不以 00 00 01 开头，跳过）
  - 视频是 MPEG-1/2 基本流（样本 1920×1080，213 帧），ffmpeg 的 `-f mpegvideo` 可直接解

用途：`video_stream()` 切出干净基本流，`decode()` 调 ffmpeg 解成 PNG 序列，GUI 逐帧播放。

CLI：
  python usm.py <usm 文件> --out 输出目录 [--fps 15] [--size 240x340]
  python usm.py --layer 0501_f10_v --out 输出目录     # 先用 cue4parse 导出该层
"""
import argparse
import os
import struct
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = Path(os.environ.get('EF27_GAME_ROOT') or HERE.parents[3])   # 发行包里 addcard 用 EF27_GAME_ROOT 指到游戏根（cue4parse -i 要用）
sys.path.insert(0, str(HERE))
import cue_env  # noqa: E402

MAGIC = b"CRID"
STREAM_START = b"\x00\x00\x01"          # MPEG 起始码前缀
SEQ = b"\x00\x00\x01\xb3"               # sequence header


def chunks(raw):
    """按 '@SFV' 扫描分块，返回 [(off, size, data)]；只保留视频块。"""
    out = []
    i = raw.find(b"@SFV")
    while i >= 0:
        if i + 32 <= len(raw):
            size = struct.unpack_from(">I", raw, i + 4)[0]
            start = i + 32
            end = i + 8 + size
            if 0 < size and end <= len(raw) and end > start:
                data = raw[start:end]
                if data.startswith(STREAM_START):
                    out.append((i, size, data))
        i = raw.find(b"@SFV", i + 4)
    return out


def video_stream(raw):
    """USM 字节 → 干净的 MPEG 基本流（丢掉目录块与非视频块）。"""
    if raw[:4] != MAGIC:
        raise ValueError("不是 USM/CRID 文件：%r" % raw[:4])
    parts = [data for _, _, data in chunks(raw)]
    if not parts:
        raise ValueError("没找到可用的 @SFV 视频块")
    return b"".join(parts)


def info(raw):
    """不落盘的信息：分辨率、块数、基本流大小。"""
    es = video_stream(raw)
    i = es.find(SEQ)
    size = None
    if i >= 0 and i + 8 <= len(es):
        v = struct.unpack_from(">I", es, i + 4)[0]
        size = (v >> 20, (v >> 8) & 0xFFF)
    return {"chunks": len(chunks(raw)), "es_bytes": len(es), "resolution": size,
            "pictures": es.count(b"\x00\x00\x01\x00")}


def _cue_dir():
    return cue_env.cue_dir()


def _aes_key():
    return cue_env.aes_key()


def _export_files(pattern, folder, tries=3):
    """cue4parse 导 `-f raw`；同名 .uasset/.usm 偶尔撞车，重试几次。"""
    folder = Path(folder)
    key = _aes_key()
    if not key:
        raise RuntimeError('找不到 AES key（打包版设 EF27_CARD_KEY，开发版读 skill 手册）')
    exe = _cue_dir() / 'cue4parse.exe'
    if not exe.is_file():
        raise RuntimeError('cue4parse 不在：%s' % exe)
    last = None
    for _ in range(tries):
        folder.mkdir(parents=True, exist_ok=True)
        cmd = [str(exe), '-i', str(ROOT / 'game'), '-k', key, *cue_env.args(),
               '-p', pattern, '-o', str(folder.resolve()), '-f', 'raw', '-y']
        r = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8',
                           errors='ignore', timeout=300,
                           creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        if r.returncode == 0:
            return [p for p in folder.rglob('*') if p.is_file()]
        last = RuntimeError('cue4parse 退出码 %s：%s' % (r.returncode, (r.stderr or '')[-200:]))
    raise last


def _ffmpeg(args, timeout=300):
    exe = cue_env.ffmpeg()
    cmd = [exe, "-hide_banner", "-loglevel", "error", "-y"] + args
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                       errors="ignore", timeout=timeout,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if r.returncode != 0:
        raise RuntimeError("ffmpeg 失败：%s" % (r.stderr or r.stdout).strip()[-400:])
    return r


def decode(usm_path, out_dir, fps=None, size=None, pattern="f_%04d.png"):
    """把 USM 解成 PNG 帧序列，返回帧文件列表（按序号）。"""
    usm_path = Path(usm_path)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    es = video_stream(usm_path.read_bytes())
    es_path = out_dir / (usm_path.stem + ".m2v")
    es_path.write_bytes(es)
    vf = []
    if fps:
        vf.append("fps=%s" % fps)
    if size:
        vf.append("scale=%d:%d:flags=lanczos" % size)
    args = ["-f", "mpegvideo", "-i", str(es_path)]
    if vf:
        args += ["-vf", ",".join(vf)]
    try:
        _ffmpeg(args + ["-vsync", "0", "-start_number", "1", str(out_dir / pattern)])
    except RuntimeError as exc:
        # ffmpeg 7+ 去掉了 -vsync（改成 -fps_mode）；老版本没有 -fps_mode，两种都试
        if "-vsync" in str(exc) or "vsync" in str(exc):
            _ffmpeg(args + ["-fps_mode", "passthrough", "-start_number", "1",
                            str(out_dir / pattern)])
        else:
            raise
    frames = sorted(out_dir.glob(pattern.replace("%04d", "*")))
    return frames, {"es_bytes": len(es), "frames": len(frames)}


def fetch_layer(layer, folder):
    """用 cue4parse 导出指定动效层的 .usm（层名如 0501_f10_v）。

    层名未必等于影片名（如 `0500_f10_v` 没有对应 usm，只有 `0500_0_f10_v`），
    所以先按同名找，找不到再从 FileManaMovie 里读它真正引用的影片名再导一次。
    """
    import re

    folder = Path(folder)
    files = _export_files("*%s*" % layer, folder)
    want = (layer + ".usm").lower()
    usm = [p for p in files if p.name.lower() == want]
    if usm:
        return usm[0]

    ref = None
    for p in files:
        if p.suffix.lower() != ".uasset":
            continue
        m = re.search(rb"PlayerCard/([A-Za-z0-9_.]+\.usm)", p.read_bytes())
        if m:
            ref = m.group(1).decode("ascii")
            break
    if ref and ref.lower() != want:
        more = _export_files("*%s*" % ref[:-4], folder)
        usm = [p for p in more if p.name.lower() == ref.lower()]
        if usm:
            return usm[0]
    raise RuntimeError("没导出到 %s.usm：该层可能没有影片（或者影片名不是层名）" % layer)


def main():
    ap = argparse.ArgumentParser(description="USM 去封装 + 解码成帧")
    ap.add_argument("usm", nargs="?", help="USM 文件路径")
    ap.add_argument("--layer", help="动效层名（如 0501_f10_v），自动用 cue4parse 导出")
    ap.add_argument("--out", default=".tmp/usm-frames")
    ap.add_argument("--fps", type=float, help="抽帧帧率（默认保留原始）")
    ap.add_argument("--size", help="缩放，如 240x340")
    ap.add_argument("--info", action="store_true", help="只看信息不落盘")
    args = ap.parse_args()

    path = Path(args.usm) if args.usm else fetch_layer(args.layer, Path(".tmp") / "usm-src")
    raw = path.read_bytes()
    meta = info(raw)
    print("%s  %d B  块=%d  基本流=%d B  %s  图像头=%d"
          % (path.name, len(raw), meta["chunks"], meta["es_bytes"],
             ("%dx%d" % meta["resolution"]) if meta["resolution"] else "?", meta["pictures"]))
    if args.info:
        return 0
    size = tuple(int(x) for x in args.size.split("x")) if args.size else None
    frames, m = decode(path, args.out, args.fps, size)
    print("解出 %d 帧 → %s" % (len(frames), args.out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
