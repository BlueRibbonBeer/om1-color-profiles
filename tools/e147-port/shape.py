#!/usr/bin/env python3
"""Find a function's counterparts in other builds by instruction shape.

    python -I shape.py REF TAG... ADDR [ADDR ...]

REF: the build (e143 | e146 | e147) whose function at run-time address ADDR is the reference;
TAG...: the builds to look in. Prints entry, extent, callers and the best matches.
"""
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

args = sys.argv[1:]
ref = fwidx.Img(args[0])
tags = []
i = 1
while i < len(args) and args[i] in ('e143', 'e146', 'e147'):
    tags.append(args[i])
    i += 1
addrs = [int(x, 0) for x in args[i:]]
imgs = {t: fwidx.Img(t) for t in tags}


def shape(ref, img, e, K=16):
    tok = ref.func_tokens(e)
    out = []
    for k in fwidx.find(img, tok, K):
        f = img.entry(int(img.a[k]))
        if f is None:
            continue
        try:
            s, r = fwidx.score(tok, img.func_tokens(f))
        except TypeError:
            continue
        out.append((f, s, r))
    out.sort(key=lambda x: (-x[1], -min(x[2], 1 / x[2])))
    return out


for a in addrs:
    e = ref.entry(a)
    if e is None:
        print(f'{a:#010x}: below the first entry in {ref.name}')
        continue
    info = ref.entry_info(e)
    print(f'== {ref.name} function {e:#010x} (holds {a:#x}): {info[1]} bytes, {len(ref.func(e))} instructions, {info[2]} callers')
    for t, img in imgs.items():
        m = shape(ref, img, e)
        print(f'   in {t}: {len(m)} candidate(s)')
        for f, s, r in m[:5]:
            fi = img.entry_info(f)
            print(f'      {f:#010x}  shape {s:.3f}  length ratio {r:.2f}  ({fi[1]} bytes, {fi[2]} callers)')
