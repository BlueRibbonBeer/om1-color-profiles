#!/usr/bin/env python3
"""List every decoded instruction (project instruction table) whose immediate is a given value.

    python -I immscan.py TAG VALUE [VALUE ...] [--near]      TAG: e146 | e147 | e143 (stock main blocks)

VALUE: hex or decimal. Matches imm16 / imm32 of the usual immediate forms at instruction
boundaries (the table from stage--tools: /srv/s0/<tag>.tbl). --near: also list the
instruction right before and after each hit.
"""
import os
import struct
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
OMS = HERE.parent
WSL = r'\\wsl.localhost\Ubuntu\srv\s0'
REC = np.dtype([('addr', '<u4'), ('len', 'u1'), ('b0', 'u1'), ('b1', 'u1'), ('kind', 'u1'), ('pad', 'u1'), ('target', '<u4')])


def main():
    args = [x for x in sys.argv[1:] if x != '--near']
    near = '--near' in sys.argv
    tag = args[0]
    vals = [int(x, 0) for x in args[1:]]
    t = np.fromfile(os.path.join(WSL, tag + '.tbl'), dtype=REC)
    img = (OMS / 'e147port-out' / 'blk' / f'{tag}_blk0.bin').read_bytes()
    BASE = 0x60021020
    want16 = {v & 0xFFFF for v in vals}
    want32 = set(vals)
    n = len(t)
    for k in range(n):
        ln = int(t['len'][k])
        if ln < 3:
            continue
        off = int(t['addr'][k]) - BASE
        b0, b1 = int(t['b0'][k]), int(t['b1'][k])
        hit = None
        if ln >= 3:
            # 3-byte forms carry their imm16 at +1 (mov imm16,An/Dn); the 4-byte cmp/add imm16,Dn at +2
            off16 = off + 1 if b0 in (0x24, 0x25, 0x26, 0x27, 0x2C, 0x2D, 0x2E, 0x2F, 0x28, 0x29, 0x2A, 0x2B) else off + 2
            v16 = struct.unpack_from('<H', img, off16)[0]
            hit = None
            if ln == 3 and b0 in (0x24, 0x25, 0x26, 0x27, 0x2C, 0x2D, 0x2E, 0x2F) and v16 in want16:
                hit = f'imm16 {v16:#06x}'
            if ln == 3 and b0 in (0x28, 0x29, 0x2A, 0x2B) and v16 in want16:
                hit = f'imm16 (movhu?) {v16:#06x}'
            if ln == 4 and b0 == 0xFA and b1 in (0xC0, 0xC1, 0xC2, 0xC3, 0xC8, 0xC9, 0xCA, 0xCB):
                if v16 in want16:
                    hit = f'imm16 {v16:#06x} ({"add" if b1 < 0xC8 else "cmp"} imm16,{"a" if b1 < 0xC8 else "d"}{(b1 & 3) if b1 < 0xC8 else (b1 - 0xC8)})'
        if ln >= 6 and b0 in (0xFC, 0xFD):
            v32 = struct.unpack_from('<I', img, off + 2)[0]
            if v32 in want32:
                hit = f'imm32 {v32:#010x}'
        if hit:
            bs = img[off:off + ln]
            print(f'{BASE + off:#010x}  {bs.hex():<14} {hit}')
            if near:
                for j in (k - 1, k + 1):
                    if 0 <= j < n:
                        o = int(t['addr'][j]) - BASE
                        print(f'      {"before" if j < k else "after "} {BASE + o:#010x}  {img[o:o + int(t["len"][j])].hex()}')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
