#!/usr/bin/env python3
"""Side-by-side disassembly of the same window in two builds (block 3 or main block).

    python -I sidedump.py TAGA TAGB ADDR LEN [ADDR LEN ...]

Both windows start at the same address; lines are printed as
`A: addr bytes text | B: bytes text`, with '*' where the bytes differ.
"""
import subprocess
import sys
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from dis import dis  # noqa: E402


def main():
    a = sys.argv[1:]
    ta, tb = a[0], a[1]
    for i in range(2, len(a), 2):
        addr, n = int(a[i], 0), int(a[i + 1], 0)
        da = [x for x in dis(ta, addr, n) if x[0] is not None]
        db = [x for x in dis(tb, addr, n) if x[0] is not None]
        print(f'==== {ta} vs {tb} @ {addr:#x} +{n:#x}')
        for k in range(max(len(da), len(db))):
            la = da[k] if k < len(da) else (0, '', '')
            lb = db[k] if k < len(db) else (0, '', '')
            m = '*' if la[1] != lb[1] else ' '
            print(f"{m} {la[0]:#08x} {la[1]:<14s} {la[2]:<46s}| {lb[1]:<14s} {lb[2]}")


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
