#!/usr/bin/env python3
"""Function-level comparison between builds: E143's UI_IN key init and its counterparts.

    python -I uin.py e146 0x601723af e147 0x6017a134

Prints, for each build given (TAG ADDR), the function's extent, callers, the calls it makes, and the
32-bit immediates it loads (addresses of tables / RAM words), side by side.
"""
import bisect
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

args = sys.argv[1:]
pairs = [(args[i], int(args[i + 1], 0)) for i in range(0, len(args), 2)]
imgs = {}


def img(t):
    if t not in imgs:
        imgs[t] = fwidx.Img(t)
    return imgs[t]


def dump(tag, addr):
    im = img(tag)
    e = im.entry(addr)
    f = im.func(e)
    end = int(f['addr'][-1]) + int(f['len'][-1])
    print(f'==== {tag}: function {e:#010x} .. {end:#010x} ({end - e} bytes, {len(f)} instructions), {im.ncallers.get(e, 0)} caller(s): '
          f'{[hex(x) for x in im.callers(e)]}')
    data = im.img
    calls = im.calls_in(e)
    # immediates of FC-page forms: 6-byte instructions whose first byte is 0xfc/0xfd
    imms = []
    for rec in f:
        a, ln, b0, b1 = int(rec['addr']), int(rec['len']), int(rec['b0']), int(rec['b1'])
        if ln == 6 and b0 in (0xFC, 0xFD):
            v = struct.unpack_from('<I', data, a - fwidx.BASE + 2)[0]
            imms.append((a, b0, b1, v))
    return e, end, f, calls, imms


res = [dump(t, a) for t, a in pairs]
n = min(len(r[4]) for r in res)
print(f'--- {n} first 32-bit immediates of each (address: bytes -> value), lined up')
for k in range(n):
    cells = []
    for (tag, _), (e, end, f, calls, imms) in zip(pairs, res):
        a, b0, b1, v = imms[k]
        off = a - fwidx.BASE
        cells.append(f'{a:#010x} {bytes(img(tag).img[off:off + 6]).hex()} -> {v:#010x}')
    print('   ' + '   |   '.join(cells))


for (tag, _), (e, end, f, calls, imms) in zip(pairs, res):
    tg = {}
    for at, to in calls:
        tg.setdefault(to, []).append(at)
    print(f'--- {tag}: calls made by {e:#x}: ' + '; '.join(f'{to:#x} x{len(a)} ({img(tag).ncallers.get(to, 0)} callers)' for to, a in sorted(tg.items())))
