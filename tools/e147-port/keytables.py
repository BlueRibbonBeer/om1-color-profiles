#!/usr/bin/env python3
"""Dump the key-matrix tables of a build and line them up.

    python -I keytables.py

The key init (E143 0x6016e64e / E146 0x601723af / E147 0x6017a134, all the same shape) reads
  ptrA = (PTRA)[variant]   -> bank A's records (12 bytes each: {u32 pin, u32 attr, u32 x}; 0xff = unused)
  ptrB = (PTRB)[variant]   -> bank B's records
  names = NAMES[variant]   -> a byte table (record index -> index used for the driver calls)
and loops over N entries x 8 bits per bank (N = 16 on E143/E146, 13 on E147).
"""
import struct
from pathlib import Path

BASE = 0x60021020
BLK = Path(__file__).resolve().parent.parent / 'e147port-out' / 'blk'
imgs = {t: (BLK / f'{t}_blk0.bin').read_bytes() for t in ('e143', 'e146', 'e147')}
BUILDS = {
    'e143': dict(name='OM-1 v1.9', ptra=0x6034f978, ptrb=0x6034f97c, names=None, n=16),
    'e146': dict(name='OM-1 II v1.3', ptra=0x6034facc, ptrb=0x6034fac4, names=0x60239640, n=16),
    'e147': dict(name='OM-3 v1.1', ptra=0x603595f4, ptrb=0x603595f0, names=0x60240e28, n=13),
}


def u32(t, a):
    return struct.unpack_from('<I', imgs[t], a - BASE)[0]


def recs(t, a, n):
    return [struct.unpack_from('<III', imgs[t], a - BASE + 12 * i) for i in range(n)]


for var in (0, 1):
    print(f'######## variant {var} (the key init reads entry [variant])')
    for t, b in BUILDS.items():
        pa, pb = u32(t, b['ptra'] + 4 * var), u32(t, b['ptrb'] + 4 * var)
        print(f'== {b["name"]} ({t}): bank A records at {pa:#010x}, bank B at {pb:#010x}')
        for tag, addr in (('A', pa), ('B', pb)):
            rows = recs(t, addr, b['n'])
            print(f'   bank {tag} ({b["n"]} entries): ' + ' '.join(f'{p:#x}' for p, _, _ in rows))
            print(f'      attrs: ' + ' '.join(f'{a:#x}' for _, a, _ in rows))
        if b['names']:
            by = imgs[t][b['names'] - BASE:b['names'] - BASE + 32]
            print(f'   name table {b["names"]:#010x}: {by.hex()}')
    print()
