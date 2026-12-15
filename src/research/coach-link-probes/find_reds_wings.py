# -*- coding: utf-8 -*-
r"""Locate the 红军双翼 string in the game text tables."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'runtime'))
import native_cpk as nc  # noqa: E402


def load(cpk_name, entry):
    with open(os.path.join(ROOT, 'game', 'cpk', cpk_name), 'rb') as fh:
        cpk = nc.Cpk(fh.read())
    raw = cpk.read(entry)
    try:
        return nc.unwrap(raw), len(raw)
    except Exception:  # noqa: BLE001
        return raw, len(raw)


for cpk_name, entry, needle in (
        ('dt261_zha_console_win.cpk', 'zha/string/all.str', '红军双翼'),
        ('dt261_eng_console_win.cpk', 'eng/string/all.str', "Reds' Wings")):
    data, raw_len = load(cpk_name, entry)
    if isinstance(needle, str):
        blob = needle.encode('utf-8')
    else:
        blob = needle
    hits = []
    i = data.find(blob)
    while i >= 0:
        hits.append(i)
        i = data.find(blob, i + 1)
    print(f'{cpk_name} :: {entry}')
    print(f'  wrapped={raw_len} unwrapped={len(data)} needle={needle!r} hits={[hex(h) for h in hits]}')
    if hits:
        lo = max(0, hits[0] - 60)
        hi = min(len(data), hits[0] + 120)
        chunk = data[lo:hi]
        parts = [p.decode('utf-8', 'replace') for p in chunk.split(b'\x00')]
        print('  neighbours:', [p for p in parts if p.strip()])
