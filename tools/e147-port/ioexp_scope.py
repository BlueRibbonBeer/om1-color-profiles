#!/usr/bin/env python3
"""Measure the IO-expander module in a stock main block: every function that touches it.

    python -I ioexp_scope.py e146 [e147]

1. finds the IOEXP/IOEXPDRV/PBH-IOEXP strings and every 32-bit reference to them
   (fc-page immediates and raw words);
2. takes the holding functions, adds their callers and callees one level out;
3. reports the cluster's functions, total bytes, and the EXTERNAL callees (outside the
   cluster) -- the APIs a transplant would have to re-target, with whether each has a
   counterpart in the other build (instruction-shape match, fwidx.shape).
"""
import re
import struct
import sys
import warnings
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
OMS = HERE.parent
sys.path.insert(0, str(OMS / 'stage0-tools'))
import fwidx  # noqa: E402

BLK = OMS / 'e147port-out' / 'blk'
for _t in ('e146', 'e143'):
    fwidx.BINS[_t] = str(BLK / f'{_t}_blk0.bin')
warnings.simplefilter('ignore')
BASE = 0x60021020


def strings(d, pat):
    return {m.start(): m.group().decode('latin-1') for m in re.finditer(pat, d)}


def refs(d, targets):
    """every 32-bit little-endian occurrence of a target address, at ANY alignment"""
    out = set()
    for t in targets:
        needle = struct.pack('<I', t)
        i = d.find(needle)
        while i >= 0:
            out.add(BASE + i)
            i = d.find(needle, i + 1)
    return out


def main():
    tag = sys.argv[1]
    other = sys.argv[2] if len(sys.argv) > 2 else None
    im = fwidx.Img(tag)
    om = fwidx.Img(other) if other else None
    pat = rb'[\x20-\x7e]{5,}'
    smap = strings(im.img, pat)
    saddrs = [a for a, s in smap.items() if re.search(r'(?i)ioexp|pbhioe', s)]
    print(f'{len(saddrs)} expander strings in {tag}')
    r = refs(im.img, saddrs)
    print(f'{len(r)} 32-bit references to them')
    inside = set()
    for a in r:
        e = im.entry(a)
        if e is not None:
            inside.add(e)
    # one level out: callers of the inside functions, and their callees
    for e in list(inside):
        for site in im.callers(e):
            f = im.entry(site)
            if f is not None:
                inside.add(f)
    # callees of inside functions (keep, to draw the boundary: cluster = reachable set that stays small)
    work = list(inside)
    seen = set(inside)
    ext = {}
    while work:
        e = work.pop()
        for at, to in im.calls_in(e):
            f = im.entry(to)
            if f is None:
                continue
            if f in seen:
                continue
            # grow only through functions that themselves reference expander RAM/strings? keep it:
            # grow everything but stop at functions with many callers (library APIs)
            n = im.ncallers.get(f, 0)
            if n >= 8:
                ext.setdefault(f, []).append(at)
                continue
            seen.add(f)
            work.append(f)
    cluster = seen
    ext_funcs = sorted(ext)
    total = 0
    print(f'cluster: {len(cluster)} functions')
    for e in sorted(cluster):
        info = im.entry_info(e)
        total += info[1]
    print(f'total cluster bytes: {total}')
    print('external callees (>=8 callers, i.e. library APIs) the cluster uses:')
    for f in ext_funcs:
        info = im.entry_info(f)
        line = f'   {f:#010x}  {info[1]:5d} B  {info[2]:3d} callers  called from {len(ext[f])} site(s)'
        if om is not None:
            m = fwidx.shape(im, om, f)
            line += f'  | in {other}: ' + (f'{m[0][0]:#010x} shape {m[0][1]:.2f}' if m else 'NO MATCH')
        print(line)
    out = Path(HERE.parent / 'e147port-out' / f'ioexp-cluster-{tag}.txt')
    with out.open('w', encoding='utf-8') as fh:
        for e in sorted(cluster):
            info = im.entry_info(e)
            fh.write(f'{e:#010x}\t{info[1]}\t{info[2]}\n')
    print('cluster list ->', out)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
