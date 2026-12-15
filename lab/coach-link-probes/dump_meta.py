# -*- coding: utf-8 -*-
import os
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
p = os.path.join(ROOT, 'data', 'gateway', 'my-team.sqlite3').replace('\\', '/')
c = sqlite3.connect('file:' + p + '?immutable=1', uri=True)
for t in ('meta', 'growth_state'):
    print('==', t)
    for row in c.execute(f'select * from {t}'):
        print('  ', row[0], '=', str(row[1])[:100])
