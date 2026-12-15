# -*- coding: utf-8 -*-
r"""Scan runtime/ and data/ for the UTF-8/UTF-16 bytes of 红军双翼 (and 63774)."""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
NEEDLES = {
    'utf8': '红军双翼'.encode('utf-8'),
    'utf16': '红军双翼'.encode('utf-16-le'),
    'id_u32': (63774).to_bytes(4, 'little'),
}

roots = [os.path.join(ROOT, 'runtime'), os.path.join(ROOT, 'data'), os.path.join(ROOT, 'studio')]
found = 0
for root in roots:
    for dirpath, dirnames, filenames in os.walk(root):
        if any(skip in dirpath for skip in ('node_modules', '.git', 'work', 'Trians')):
            continue
        for fn in filenames:
            path = os.path.join(dirpath, fn)
            try:
                size = os.path.getsize(path)
            except OSError:
                continue
            if size > 300 * 1024 * 1024:
                continue
            try:
                with open(path, 'rb') as fh:
                    blob = fh.read()
            except OSError:
                continue
            for label, needle in NEEDLES.items():
                pos = blob.find(needle)
                if pos >= 0:
                    print(f'{label:8} {os.path.relpath(path, ROOT)} @ {pos:#x}')
                    found += 1
print('hits', found)
