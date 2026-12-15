# -*- coding: utf-8 -*-
r"""Hex dump around the link-name block and search the English text table."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'runtime'))
import native_cpk as nc  # noqa: E402


def load(cpk_name, entry):
    with open(os.path.join(ROOT, 'game', 'cpk', cpk_name), 'rb') as fh:
        cpk = nc.Cpk(fh.read())
    try:
        return nc.unwrap(cpk.read(entry))
    except Exception:  # noqa: BLE001
        return cpk.read(entry)


zha = load('dt261_zha_console_win.cpk', 'zha/string/all.str')
lo, hi = 0x81a60, 0x81b90
for off in range(lo, hi, 16):
    chunk = zha[off:off + 16]
    hx = ' '.join(f'{b:02x}' for b in chunk)
    try:
        asc = chunk.decode('utf-8')
    except UnicodeDecodeError:
        asc = ''.join(chr(b) if 32 <= b < 127 else '.' for b in chunk)
    print(f'{off:06x}  {hx:<48}  {asc}')

eng = load('dt261_eng_console_win.cpk', 'eng/string/all.str')
for needle in (b"Reds", b"Wings", b"Twin Wings", b"Peerless"):
    hits = []
    i = eng.find(needle)
    while i >= 0 and len(hits) < 5:
        hits.append(i)
        i = eng.find(needle, i + 1)
    print(needle, [hex(h) for h in hits])
    for h in hits[:2]:
        print('   ', eng[max(0, h - 40):h + 60].split(b'\x00')[-2:])
