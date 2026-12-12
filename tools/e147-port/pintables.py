#!/usr/bin/env python3
"""Dump the pin tables the UI_IN key init reads, in each build.

    python -I pintables.py            (E143, E146, E147 stock main blocks; addresses found by uin.py)

E143: key init 0x6016e64e reads the record table 0x602241d0 = (0x6034f978)[variant 0]
E146: key init 0x601723af: base 0x6034facc / 0x6034fac4, record table 0x60239640
E147: key init 0x6017a134: base 0x603595f4 / 0x603595f0, record table 0x60240e28
Records are 12 bytes {u32 pin, u32 attribute, u32 x}.
"""
import struct
from pathlib import Path

BASE = 0x60021020
BLK = Path(__file__).resolve().parent.parent / 'e147port-out' / 'blk'
imgs = {t: (BLK / f'{t}_blk0.bin').read_bytes() for t in ('e143', 'e146', 'e147')}


def u32(tag, addr):
    return struct.unpack_from('<I', imgs[tag], addr - BASE)[0]


def records(tag, addr, n):
    out = []
    for i in range(n):
        pin, attr, x = struct.unpack_from('<III', imgs[tag], addr - BASE + 12 * i)
        out.append((pin, attr, x))
    return out


for tag, name, rec, base in (('e143', 'OM-1 v1.9', 0x602241d0, 0x6034f978),
                             ('e146', 'OM-1 II v1.3', 0x60239640, 0x6034facc),
                             ('e147', 'OM-3 v1.1', 0x60240e28, 0x603595f4)):
    print(f'==== {name} ({tag}): record table {rec:#x}; pointer table around {base:#x}')
    print('   pointers: ' + ', '.join(f'[{k}]{u32(tag, base + 4 * k):#010x}' for k in range(-3, 5)))
    rows = records(tag, rec, 22)
    print('   records {pin, attribute, x}:')
    for i, (pin, attr, x) in enumerate(rows):
        print(f'      {i:2d}: pin {pin:<4} attr {attr:#010x} x {x:#x}')
