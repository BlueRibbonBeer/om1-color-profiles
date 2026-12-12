#!/usr/bin/env python3
"""Byte-diff two firmware blocks (or two blocks of containers).

usage:
  python -I bdiff.py A B [--base 0x60021020] [--gap 16] [--max N] [--quiet]
                         [--lo ADDR] [--hi ADDR] [--ctx 8]

A and B are either raw decoded-block files or `container.BIN#N` (decoded
block N of an Olympus container). Differences are grouped into runs: bytes
that differ, merged when closer than --gap. Addresses are printed as
file offset and as offset + --base (the runtime address convention of the
main block), unless --lo/--hi restrict the window (runtime addresses).
"""
import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'om-emu' / 'tools'))
import olyfw  # noqa: E402


def load(spec):
    if '#' in spec:
        path, n = spec.rsplit('#', 1)
        raw = Path(path).read_bytes()
        blocks, _ = olyfw.walk(raw)
        return blocks[int(n)][2]
    return Path(spec).read_bytes()


def runs_of(mask, gap):
    """Yield (start, end) of True runs in a boolean array, merging gaps <= gap."""
    idx = np.flatnonzero(mask)
    if idx.size == 0:
        return []
    out = []
    s = p = int(idx[0])
    for i in idx[1:]:
        i = int(i)
        if i - p > gap + 1:
            out.append((s, p + 1))
            s = i
        p = i
    out.append((s, p + 1))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('a')
    ap.add_argument('b')
    ap.add_argument('--base', default='0x60021020')
    ap.add_argument('--gap', type=int, default=16)
    ap.add_argument('--max', type=int, default=60)
    ap.add_argument('--ctx', type=int, default=8)
    ap.add_argument('--lo', type=lambda x: int(x, 0), default=None)
    ap.add_argument('--hi', type=lambda x: int(x, 0), default=None)
    ap.add_argument('--quiet', action='store_true')
    ap.add_argument('--nopad', action='store_true', help='ignore runs where one side is all FF')
    args = ap.parse_args()

    a = np.frombuffer(load(args.a), dtype=np.uint8)
    b = np.frombuffer(load(args.b), dtype=np.uint8)
    n = min(a.size, b.size)
    if a.size != b.size:
        print(f'sizes differ: {a.size:#x} vs {b.size:#x}; comparing first {n:#x}')
    base = int(args.base, 0)
    lo = 0 if args.lo is None else max(0, args.lo - base)
    hi = n if args.hi is None else min(n, args.hi - base)
    ne = a[lo:hi] != b[lo:hi]
    total = int(ne.sum())
    print(f'differing bytes: {total} of {hi - lo:#x} ({100.0 * total / max(1, hi - lo):.4f}%)')
    runs = runs_of(ne, args.gap)
    print(f'runs (gap<={args.gap}): {len(runs)}')
    if args.quiet:
        return
    pages = np.unique((lo + np.flatnonzero(ne)) >> 12)
    print(f'4K pages touched: {pages.size}')
    shown = 0
    skipped_ff = 0
    for s, e in runs:
        sa, sb = a[lo + s:lo + e], b[lo + s:lo + e]
        if args.nopad and (np.all(sa == 0xFF) or np.all(sb == 0xFF)):
            skipped_ff += 1
            continue
        if shown >= args.max:
            continue
        shown += 1
        c = args.ctx
        p = max(0, s - c)
        q = min(hi - lo, e + c)
        ca = a[lo + p:lo + q].tobytes().hex()
        cb = b[lo + p:lo + q].tobytes().hex()
        mark = lambda off: ('' if off == 0 else ' ' * min(off, 2 * c)) + '^'  # noqa: E731
        print(f'  @{lo + s:#010x} (rt {base + lo + s:#010x}) len {e - s}  ndiff {int(ne[s:e].sum())}')
        print(f'      A {ca}')
        print(f'      B {cb}')
    if args.nopad:
        print(f'(skipped {skipped_ff} runs where one side is all FF)')
    if len(runs) > args.max:
        print(f'… {len(runs) - args.max} more runs not shown')


if __name__ == '__main__':
    main()
