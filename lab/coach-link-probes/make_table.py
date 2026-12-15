# -*- coding: utf-8 -*-
r"""Produce the full CoachLink mapping table (markdown) and coach link assignments."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'runtime'))
import native_cpk as nc  # noqa: E402

TPL = json.load(open(os.path.join(ROOT, 'studio', 'pc-resources', 'native-coach-links.json'), encoding='utf-8'))
templates = {t['template_id']: t for t in TPL['templates']}
styles = {r['id']: r for r in json.load(open(os.path.join(ROOT, 'studio', 'pc-resources', 'native-playing-styles.json'), encoding='utf-8'))['rows']}
ident = json.load(open(os.path.join(ROOT, 'data', 'studio', 'pc-native', 'team-identities.json'), encoding='utf-8'))

with open(os.path.join(ROOT, 'game', 'cpk', 'dt200_console_all.cpk'), 'rb') as fh:
    data = nc.unwrap(nc.Cpk(fh.read()).read('common/etc/pesdb/CoachLink.bin'))
recs = {}
for i in range(0, len(data), 8):
    r = data[i:i + 8]
    recs[r[0] | ((r[1] & 3) << 8)] = r

base = {lid: recs[lid] for lid in range(1, 33)}
vals = {lid: int.from_bytes(r, 'little') for lid, r in base.items()}
src_map, tgt_map = {}, {}
for bit in range(21, 56):
    src = [p for p in range(1, 13)
           if any(p in templates[t]['source_positions'] for t in base)
           and all(bool((vals[t] >> bit) & 1) == (p in templates[t]['source_positions']) for t in base)]
    tgt = [p for p in range(1, 13)
           if any(p in templates[t]['target_positions'] for t in base)
           and all(bool((vals[t] >> bit) & 1) == (p in templates[t]['target_positions']) for t in base)]
    if src:
        src_map[bit] = src
    if tgt:
        tgt_map[bit] = tgt

POS = {1: 'CB', 2: 'LB', 3: 'RB', 4: 'DMF', 5: 'CMF', 6: 'LMF', 7: 'RMF',
       8: 'AMF', 9: 'LWF', 10: 'RWF', 11: 'SS', 12: 'CF'}


def decode(val):
    s, g, unknown = [], [], []
    for bit in range(21, 56):
        if not (val >> bit) & 1:
            continue
        if bit in src_map:
            s += src_map[bit]
        elif bit in tgt_map:
            g += tgt_map[bit]
        else:
            unknown.append(bit)
    return sorted(set(s)), sorted(set(g)), unknown


def fmt(ps):
    return '/'.join(POS[p] for p in ps) if ps else '-'


def sname(sid):
    r = styles.get(sid)
    return f'{sid} {r["label"]} ({r["english"]})' if r else str(sid)


# coach uuid -> id, link slots
uuid2coach = ident['coaches']
links = ident['links']
coach_link = {}
for key, lid in links.items():
    uuid, slot = key.rsplit(':', 1)
    cid = uuid2coach.get(uuid)
    if cid:
        coach_link.setdefault(cid, {})[slot] = lid
names = {}
for rel in ('data/studio/pc-native/releases/dbc1b2b4b6b3439fb1243cddbc42a15e/manifest.json',):
    pass

out = []
out.append('# CoachLink.bin 解码表（dt200/dt870 通用）\n')
out.append('记录 8 字节：`id = b0 | ((b1&3)<<8)`，`source_style = b1>>2`，'
           '`target_style = b2&31`，位置字段 = bit21..55。\n')
out.append('| Link ID | 核心风格 | 关键球员风格 | 核心位置 | 关键位置 | 备注 |')
out.append('|---:|---|---|---|---|---|')
for lid in sorted(recs):
    r = recs[lid]
    v = int.from_bytes(r, 'little')
    s, g, unk = decode(v)
    src_style = r[1] >> 2
    tgt_style = r[2] & 31
    note = 'base' if lid <= 32 else '追加'
    if unk:
        note += f' 未知位 {unk}'
    if lid in (445, 489, 493, 565, 612, 623, 676, 727, 750, 777, 801, 817, 924, 953, 957, 967, 1004):
        note += ' 具名联动'
    out.append(f'| {lid} | {sname(src_style)} | {sname(tgt_style)} | {fmt(s)} | {fmt(g)} | {note} |')

out.append('\n## 个人教练（10 人）联动槽位\n')
out.append('| coach_id | Link1 (:0) | Link2 (:1) |')
out.append('|---:|---|---|')
for cid in sorted(coach_link):
    d = coach_link[cid]
    out.append(f'| {cid} | {d.get("0", "-")} | {d.get("1", "-")} |')

text = '\n'.join(out)
path = os.path.join(HERE, 'coach-link-table.md')
with open(path, 'w', encoding='utf-8') as fh:
    fh.write(text)
print(text)
