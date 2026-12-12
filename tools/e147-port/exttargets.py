#!/usr/bin/env python3
"""Where do the main firmware's calls and jumps go outside its own image?

    python -I exttargets.py TAG [TAG ...]        TAG: e143 | e146 | e147

Reads the project's instruction tables (call / jmp sites with their targets). A linear sweep
also "finds" calls in data, so single stray targets are noise; this prints the 64 KiB regions
outside the main block's own run-time image that collect the most sites, and then everything
aimed at the startup block's load address (0x00000000..0x0003ffff) and at the region om-emu
maps a "library" to for E147 (0x3ffc8000..0x3ffff800).
"""
import os
import sys
from collections import Counter

import numpy as np

WSL = '//wsl.localhost/Ubuntu/srv/s0'
REC = np.dtype([('addr', '<u4'), ('len', 'u1'), ('b0', 'u1'), ('b1', 'u1'), ('kind', 'u1'), ('pad', 'u1'), ('target', '<u4')])
IMG_LO, IMG_HI = 0x60021020, 0x60021020 + 33554368

for tag in sys.argv[1:]:
    t = np.fromfile(os.path.join(WSL, tag + '.tbl'), dtype=REC)
    for kind, name in ((1, 'call'), (2, 'jmp')):
        k = t['kind'] == kind
        tg = t['target'][k].astype(np.int64)
        out = tg[(tg < IMG_LO) | (tg >= IMG_HI)]
        regions = Counter(int(x) >> 16 for x in out)
        top = sorted(regions.items(), key=lambda kv: -kv[1])[:8]
        print(f'{tag}: {int(out.size)} {name} sites with a target outside the main image; busiest 64K regions: '
              + ', '.join(f'{r << 16:#010x} x{n}' for r, n in top))
        for lo, hi, label in ((0x00000000, 0x00040000, 'startup block at 0'), (0x3FFC8000, 0x3FFFF800, 'library region 0x3ffc8000')):
            sel = tg[(tg >= lo) & (tg < hi)]
            c = Counter(int(x) for x in sel)
            if c:
                print(f'      into the {label}: {int(sel.size)} sites, {len(c)} distinct targets, '
                      f'targets {min(c):#010x}..{max(c):#010x}; first {[hex(x) for x in sorted(c)[:8]]}')
                sites = t['addr'][k][(tg >= lo) & (tg < hi)]
                print(f'      from e.g. {[hex(int(a)) for a in sorted(set(sites.tolist()))[:6]]}')
            else:
                print(f'      into the {label}: none')
