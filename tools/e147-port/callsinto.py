#!/usr/bin/env python3
"""Describe the main firmware's calls into a given address range: how many, from where, sample bytes.

    python -I callsinto.py TAG LO HI [--samples N] [--from LO HI]

TAG: e143 | e146 | e147 (instruction tables + stock main blocks). LO/HI bound the targets.
--from bounds the call sites (run-time addresses) in the main image.
"""
import argparse
import os
import sys
from collections import Counter

import numpy as np

WSL = '//wsl.localhost/Ubuntu/srv/s0'
BLK = '//wsl.localhost/Ubuntu'  # unused; the stock blocks are read from the Windows side
from pathlib import Path  # noqa: E402
HERE = Path(__file__).resolve().parent.parent
REC = np.dtype([('addr', '<u4'), ('len', 'u1'), ('b0', 'u1'), ('b1', 'u1'), ('kind', 'u1'), ('pad', 'u1'), ('target', '<u4')])
BASE = 0x60021020

ap = argparse.ArgumentParser()
ap.add_argument('tag')
ap.add_argument('lo', type=lambda x: int(x, 0))
ap.add_argument('hi', type=lambda x: int(x, 0))
ap.add_argument('--samples', type=int, default=12)
ap.add_argument('--from', dest='flo', type=lambda x: int(x, 0), nargs=2, default=None)
a = ap.parse_args()

t = np.fromfile(os.path.join(WSL, a.tag + '.tbl'), dtype=REC)
img = (HERE / 'e147port-out' / 'blk' / f'{a.tag}_blk0.bin').read_bytes()
k = (t['kind'] == 1)
tg = t['target'].astype(np.int64)
at = t['addr'].astype(np.int64)
sel = k & (tg >= a.lo) & (tg < a.hi)
if a.flo:
    sel &= (at >= a.flo[0]) & (at < a.flo[1])
sites, targets = at[sel], tg[sel]
print(f'{a.tag}: {int(sel.sum())} call sites into {a.lo:#x}..{a.hi:#x}; {len(set(targets.tolist()))} distinct targets')
regions = Counter(int(x) >> 16 for x in sites)
print('  call sites by 64K region of the main image (busiest 12):')
for r, n in sorted(regions.items(), key=lambda kv: -kv[1])[:12]:
    print(f'      {r << 16:#010x}  x{n}')
if a.flo is None:
    # is a whole slice of the image "code that calls there"?  count sites per 64 MiB and the share of all calls
    allc = k
    for r in sorted(regions):
        tot = int((allc & (at >= r << 16) & (at < (r + 1) << 16)).sum())
        if tot >= 20:
            print(f'      region {r << 16:#010x}: {regions[r]} of its {tot} call sites ({100.0 * regions[r] / tot:.1f}%) go there')
print('  samples (site: bytes -> target):')
for s, g in list(zip(sites.tolist(), targets.tolist()))[: a.samples]:
    o = int(s) - BASE
    print(f'      {int(s):#010x}: {img[o:o + 7].hex()} -> {int(g):#010x}')
tc = Counter(int(x) >> 16 for x in targets)
print('  targets by 64K:', ', '.join(f'{r << 16:#010x} x{n}' for r, n in sorted(tc.items())))
