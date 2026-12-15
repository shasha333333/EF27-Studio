# -*- coding: utf-8 -*-
r"""Inspect CoachLink.bin / Coach.bin from dt200 and dt870 (read-only)."""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'runtime'))
import native_cpk as nc  # noqa: E402

TARGETS = [493, 924, 565, 817, 750, 953, 777, 1004]


def load(name):
    with open(os.path.join(ROOT, 'game', 'cpk', name), 'rb') as fh:
        return nc.Cpk(fh.read())


def get(cpk, entry):
    raw = cpk.read(entry)
    try:
        return nc.unwrap(raw), 'unwrap'
    except Exception:  # noqa: BLE001
        return raw, 'raw'


def hexdump(b, base=0, n=256):
    out = []
    for off in range(0, min(len(b), n), 16):
        chunk = b[off:off + 16]
        hx = ' '.join(f'{x:02x}' for x in chunk)
        asc = ''.join(chr(x) if 32 <= x < 127 else '.' for x in chunk)
        out.append(f'{base+off:08x}  {hx:<47}  {asc}')
    return '\n'.join(out)


for cpkname in ('dt200_console_all.cpk', 'dt870_console_win.cpk'):
    cpk = load(cpkname)
    print(f'##### {cpkname}')
    for entry in ('common/etc/pesdb/CoachLink.bin', 'common/etc/pesdb/Coach.bin',
                  'common/etc/pesdb/CoachBooster.bin', 'common/etc/pesdb/CoachVariationDetail.bin'):
        data, how = get(cpk, entry)
        print(f'--- {entry}  {how}  size={len(data)}')
        if entry.endswith('CoachLink.bin'):
            print(hexdump(data, 0, 384))
            for t in TARGETS:
                for fmt, lab in (('<H', 'u16'), ('<I', 'u32')):
                    pat = struct.pack(fmt, t)
                    hits = []
                    i = data.find(pat)
                    while i >= 0 and len(hits) < 8:
                        hits.append(i)
                        i = data.find(pat, i + 1)
                    if hits:
                        print(f'   {t} as {lab}: {hits}')
        else:
            print(hexdump(data, 0, 64))
