#!/usr/bin/env python3
"""Does the main firmware call or jump into the updater/startup block (load address 0, 256 KiB)?

    python -I lowtargets.py TAG [TAG ...]       TAG: e143 | e146 | e147

Reads the project's instruction tables (call / jmp sites with their targets) and lists the
distinct targets below 0x00200000, with how many sites aim at each and where.
"""
import os
import sys
from collections import Counter

import numpy as np

WSL = '//wsl.localhost/Ubuntu/srv/s0'
REC = np.dtype([('addr', '<u4'), ('len', 'u1'), ('b0', 'u1'), ('b1', 'u1'), ('kind', 'u1'), ('pad', 'u1'), ('target', '<u4')])

for tag in sys.argv[1:]:
    t = np.fromfile(os.path.join(WSL, tag + '.tbl'), dtype=REC)
    for kind, name in ((1, 'call'), (2, 'jmp')):
        k = t['kind'] == kind
        tg = t['target'][k]
        at = t['addr'][k]
        low = tg < 0x00200000
        cnt = Counter(int(x) for x in tg[low])
        print(f'{tag}: {int(low.sum())} {name} sites with a target below 0x00200000, {len(cnt)} distinct targets')
        for target, n in sorted(cnt.items())[:40]:
            where = sorted(int(a) for a, x in zip(at, tg) if x == target)[:3]
            print(f'      -> {target:#010x}  x{n:<4} from {[hex(w) for w in where]}')
