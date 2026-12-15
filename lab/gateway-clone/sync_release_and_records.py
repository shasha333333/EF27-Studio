# -*- coding: utf-8 -*-
"""把 game\\cpk 里改过的 dt870 同步到 release 目录，并更新两处哈希登记。

不碰 Download（沙箱写不了），Download 那份由用户手动替换。
"""
import hashlib
import os
import shutil

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
SRC = os.path.join(ROOT, 'game', 'cpk', 'dt870_console_win.cpk')
REL = os.path.join(ROOT, 'data', 'studio', 'pc-native', 'releases',
                   'd1295335996c49f384825664e6d5da44', 'dt870_console_win.cpk')
INST = os.path.join(ROOT, 'data', 'gateway', 'pc-installed.json')
MAN = os.path.join(ROOT, 'data', 'studio', 'pc-native', 'releases',
                   'd1295335996c49f384825664e6d5da44', 'manifest.json')
OLD = 'a49b2b4480b4f3cada3829afea876dcd30ee56b9a101e7d1309817fdddcf2aec'


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for c in iter(lambda: f.read(1 << 20), b''):
            h.update(c)
    return h.hexdigest()


h = sha(SRC)
n = os.path.getsize(SRC)
shutil.copyfile(SRC, REL)
inst = open(INST, encoding='utf-8').read()
man = open(MAN, encoding='utf-8').read()
inst2 = inst.replace(OLD, h)
man2 = man.replace(OLD, h).replace('"live_cpk_bytes": 36816896', '"live_cpk_bytes": %d' % n)
open(INST, 'w', encoding='utf-8', newline='\n').write(inst2)
open(MAN, 'w', encoding='utf-8', newline='\n').write(man2)
print('release', sha(REL), os.path.getsize(REL))
print('records updated; manifest occurrences of new hash:', man2.count(h))
