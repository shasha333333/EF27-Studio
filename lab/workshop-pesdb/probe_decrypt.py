# 只读探测 2：player_runtime.decrypt(blob, name) 能否在外部进程解 players.json
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'runtime'))

rel = os.path.join(ROOT, 'data', 'studio', 'pc-native', 'releases',
                   'd1295335996c49f384825664e6d5da44', 'players.json')
blob = open(rel, 'rb').read()

import player_runtime as pr

print('decrypt signature test:')
for name in ('players.json', 'players', 'releases/players.json'):
    try:
        r = pr.decrypt(blob, name)
        print('  name=%-24s -> %s len=%s' % (name, type(r).__name__, len(r) if hasattr(r, '__len__') else '?'))
    except Exception as e:
        print('  name=%-24s -> %s: %s' % (name, type(e).__name__, str(e)[:200]))

print()
for fn in ('require_gateway_session', 'certified_game_pid', 'game_launch_proof', 'protected_stat'):
    f = getattr(pr, fn, None)
    print('  %-24s %s' % (fn, getattr(f, '__doc__', None) or repr(f)[:120]))
