# 只读探测：runtime 里的解密能力对外部进程是否可用（决定 players.json 能不能自造）
import os
import sys
import traceback

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
RT = os.path.join(ROOT, 'runtime')
sys.path.insert(0, RT)

data = None
rel = os.path.join(ROOT, 'data', 'studio', 'pc-native', 'releases',
                   'd1295335996c49f384825664e6d5da44', 'players.json')
with open(rel, 'rb') as f:
    data = f.read(4096)

for name in ('player_runtime', 'player_crypto', 'personal_runtime'):
    try:
        m = __import__(name)
    except Exception as e:
        print('%-16s import FAIL %s: %s' % (name, type(e).__name__, e))
        continue
    fns = [x for x in dir(m) if not x.startswith('_')]
    print('%-16s OK  attrs=%d  %s' % (name, len(fns), ', '.join(fns[:24])))
    for fn in ('decrypt', 'decode', 'unwrap', 'read'):
        if hasattr(m, fn):
            try:
                r = getattr(m, fn)(data)
                print('   %s.%s -> %s len=%s' % (name, fn, type(r).__name__, len(r) if hasattr(r, '__len__') else '?'))
            except Exception as e:
                print('   %s.%s -> %s: %s' % (name, fn, type(e).__name__, str(e)[:120]))
