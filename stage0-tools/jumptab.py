#!/usr/bin/env python3
"""A switch's jump table (u32 targets), each target grouped with the case's function entry (stage 0; read-only).

    python -I jumptab.py <img> <table> [count] [--func]
targets sharing an address are one case; the listing shows which values share it and the function holding the case.
"""
import struct
import sys

sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import fwidx


def main(argv):
    im = fwidx.Img(argv[0])
    table, n = int(argv[1], 16), int(argv[2]) if len(argv) > 2 and not argv[2].startswith('--') else 64
    rows = []
    for i in range(n):
        a = struct.unpack_from('<I', im.img, table - fwidx.BASE + 4 * i)[0]
        rows.append((i, a))
    groups = {}
    for i, a in rows:
        groups.setdefault(a, []).append(i)
    for a, vals in sorted(groups.items()):
        e = im.entry(a)
        info = im.entry_info(a) or (None, 0, 0)
        print('%-22s case 0x%08x  (function 0x%08x, %d B, %d callers)' % (','.join(str(v) for v in vals), a, e or 0, info[1], info[2]))


if __name__ == '__main__':
    main(sys.argv[1:])
