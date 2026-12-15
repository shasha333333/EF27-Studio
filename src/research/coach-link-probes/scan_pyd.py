# -*- coding: utf-8 -*-
r"""Scan pyd/dll binaries for CoachLink-related strings and nearby identifiers."""
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))

targets = ['pc_growth_gateway.pyd', 'pc_booster_effects.pyd', 'native_cpk.pyd',
           'personal_runtime.pyd', 'player_runtime.pyd', 'pc_draw_toty.pyd']
needles = [b'CoachLink', b'condition_mode', b'link_id', b'source_style', b'target_style',
           b'CoachBooster', b'ability_id']

for t in targets:
    path = os.path.join(ROOT, 'runtime', t)
    if not os.path.exists(path):
        continue
    blob = open(path, 'rb').read()
    print(f'== {t} ({len(blob)} bytes)')
    for nd in needles:
        idx = blob.find(nd)
        hits = 0
        while idx >= 0 and hits < 3:
            chunk = blob[max(0, idx - 120):idx + 160]
            txt = re.sub(rb'[^\x20-\x7e]', b'.', chunk).decode('ascii')
            print(f'  {nd.decode():<16} @{idx}: {txt}')
            idx = blob.find(nd, idx + 1)
            hits += 1
