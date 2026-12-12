#!/usr/bin/env python3
"""Side-by-side disassembly of the places where two main blocks differ.

    python -I disdiff.py A B <tagA> <tagB> [--lo X] [--hi Y] [--before 6] [--after 6] [--runs FILE]

A, B: decoded main blocks (offset + 0x60021020 = runtime address); tagA / tagB name
the copies in WSL /root/p3 (<tag>.bin) that objdump reads. For every difference
run (bytes closer than 8 joined) the instruction containing it is found with the
instruction table of tagA's stock build (--tbl), then --before instructions
before and --after after are disassembled in both images and printed together.
Lines whose bytes differ get a '*'.
"""
import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
BASE = 0x60021020
WSL = r'\\wsl.localhost\Ubuntu\srv\s0'
REC = np.dtype([('addr', '<u4'), ('len', 'u1'), ('b0', 'u1'), ('b1', 'u1'), ('kind', 'u1'), ('pad', 'u1'), ('target', '<u4')])
LINE = re.compile(r'^\s*([0-9a-f]+):\s+((?:[0-9a-f]{2}\s)*)(.*)$')
# objdump prints imm32 of the FC-page forms in decimal; show them as hex too
DEC = re.compile(r'^(-?\d+),(d[0-3]|a[0-3])$')


def fix_text(t):
    m = DEC.match(t)
    if m:
        v = int(m.group(1)) & 0xFFFFFFFF
        return f'{v:#010x},{m.group(2)}'
    return t
STOCK_TBL = {'port': 'e146', 'e146': 'e146', 'e147': 'e147', 'e143': 'e143'}


def load_tbl(tag):
    return np.fromfile(os.path.join(WSL, STOCK_TBL[tag] + '.tbl'), dtype=REC)['addr']


def objdump(tag, addr, n):
    cmd = ['wsl', '-u', 'root', '--', 'bash',
           '/mnt/c/Users/Administrator/Desktop/OMS/e147port-tools/wsl_dis.sh', tag, hex(addr), hex(n)]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace')
    out = []
    for ln in r.stdout.splitlines():
        m = LINE.match(ln)
        if m:
            parts = re.sub(r'\s+', ' ', m.group(3).strip()).split(' ', 1)
            out.append((int(m.group(1), 16), m.group(2).replace(' ', ''),
                        parts[0] + ' ' + fix_text(parts[1]) if len(parts) > 1 else parts[0]))
    return out


def runs_of(mask, gap):
    idx = np.flatnonzero(mask)
    if idx.size == 0:
        return []
    out, s, p = [], int(idx[0]), int(idx[0])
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
    ap.add_argument('taga')
    ap.add_argument('tagb')
    ap.add_argument('--lo', type=lambda x: int(x, 0), default=0)
    ap.add_argument('--hi', type=lambda x: int(x, 0), default=None)
    ap.add_argument('--before', type=int, default=6)
    ap.add_argument('--after', type=int, default=6)
    ap.add_argument('--gap', type=int, default=8)
    ap.add_argument('--all', action='store_true', help='print every run (default: skip nothing)')
    args = ap.parse_args()

    a = np.frombuffer(Path(args.a).read_bytes(), dtype=np.uint8)
    b = np.frombuffer(Path(args.b).read_bytes(), dtype=np.uint8)
    hi = a.size if args.hi is None else min(a.size, args.hi - BASE)
    lo = max(0, args.lo - BASE)
    ne = a[lo:hi] != b[lo:hi]
    addrs = load_tbl(args.taga)
    for s, e in runs_of(ne, args.gap):
        s += lo
        e += lo
        # instruction containing the first differing byte (table addresses are runtime)
        i = int(np.searchsorted(addrs, BASE + s, side='right')) - 1
        i0 = max(0, i - args.before)
        start = int(addrs[i0]) - BASE
        j = int(np.searchsorted(addrs, BASE + e - 1, side='right')) - 1
        j1 = min(len(addrs) - 1, j + args.after)
        end = int(addrs[j1]) - BASE + 8
        print(f'==== run @{s:#x} rt {BASE + s:#010x} len {e - s}  (slice {BASE + start:#x}..{BASE + end:#x})')
        da = objdump(args.taga, BASE + start, end - start)
        db = objdump(args.tagb, BASE + start, end - start)
        n = max(len(da), len(db))
        for k in range(n):
            la = da[k] if k < len(da) else (0, '', '')
            lb = db[k] if k < len(db) else (0, '', '')
            mark = '*' if la[1] != lb[1] else ' '
            print(f"{mark} {la[0]:#010x} {la[1]:<16s} {la[2]:<44s} | {lb[1]:<16s} {lb[2]}")


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
