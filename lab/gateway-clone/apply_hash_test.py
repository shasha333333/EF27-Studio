# -*- coding: utf-8 -*-
"""把改过的 dt870 同步到 Download / release 目录，并更新两处哈希登记。

登记里的旧哈希从 pc-installed.json 现读，所以可以反复跑。
用法： python -B work/ef27-gateway-clone/apply_hash_test.py [--apply]
"""
import hashlib
import json
import os
import shutil
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
SRC = os.path.join(ROOT, 'game', 'cpk', 'dt870_console_win.cpk')
DL = os.path.join(ROOT, 'game', 'ProgramData', 'KONAMI', 'eFootball', 'ST', 'Download', 'dt870_console_win.cpk')
REL = os.path.join(ROOT, 'data', 'studio', 'pc-native', 'releases',
                   'd1295335996c49f384825664e6d5da44', 'dt870_console_win.cpk')
INSTALLED = os.path.join(ROOT, 'data', 'gateway', 'pc-installed.json')
MANIFEST = os.path.join(ROOT, 'data', 'studio', 'pc-native', 'releases',
                        'd1295335996c49f384825664e6d5da44', 'manifest.json')


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for c in iter(lambda: f.read(1 << 20), b''):
            h.update(c)
    return h.hexdigest()


def main():
    apply_ = '--apply' in sys.argv
    inst = open(INSTALLED, encoding='utf-8').read()
    inst_json = json.loads(inst)
    old = inst_json['live_cpk_sha256']
    old_bytes = os.path.getsize(DL)
    new = sha(SRC)
    size = os.path.getsize(SRC)
    print('old', old, old_bytes, '-> new', new, size)
    if old == new:
        print('nothing to do')
        return
    man = open(MANIFEST, encoding='utf-8').read()
    assert man.count(old) == 2, man.count(old)
    if not apply_:
        print('DRY RUN')
        return
    shutil.copyfile(SRC, REL)
    try:
        shutil.copyfile(SRC, DL)
        print('download updated')
    except PermissionError as exc:
        print('DOWNLOAD COPY FAILED:', exc)
    inst2 = inst.replace(old, new)
    man2 = man.replace(old, new).replace('"live_cpk_bytes": %d' % old_bytes,
                                         '"live_cpk_bytes": %d' % size)
    open(INSTALLED, 'w', encoding='utf-8', newline='\n').write(inst2)
    open(MANIFEST, 'w', encoding='utf-8', newline='\n').write(man2)
    print('records updated; download sha', sha(DL), 'release sha', sha(REL))


if __name__ == '__main__':
    main()
