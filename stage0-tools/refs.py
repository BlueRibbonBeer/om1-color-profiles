#!/usr/bin/env python3
"""Every 32-bit word in the image that points into an address range (stage 0; read-only).

    python -I refs.py <img> <lo> <hi> [--code]        words in [lo, hi): address, value, the two bytes before it (fc/fe
                                                     before the word = a `mov imm32` in code), the function holding it
    python -I refs.py <img> --words <lo> <hi>         the range's own words that are pointers (a pointer table), with names
"""
import struct
import sys

sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import fwidx
import numpy as np


def main(argv):
    im = fwidx.Img(argv[0])
    a = np.frombuffer(im.img, dtype=np.uint8)
    if argv[1] == '--words':
        lo, hi = int(argv[2], 16), int(argv[3], 16)
        for ad in range(lo, hi, 4):
            v = struct.unpack_from('<I', im.img, ad - fwidx.BASE)[0]
            if 0x60021020 <= v < 0x62021020:
                print('  0x%08x -> 0x%08x' % (ad, v))
        return
    lo, hi = int(argv[1], 16), int(argv[2], 16)
    rows = []
    for k in range(4):
        w = np.frombuffer(a[k:], dtype='<u4', count=(len(a) - k) // 4)
        for i in np.flatnonzero((w >= lo) & (w < hi)):
            off = 4 * int(i) + k
            rows.append((fwidx.BASE + off, int(w[i]), int(a[off - 2]) if off > 1 else 0, int(a[off - 1]) if off else 0))
    for ad, v, p2, p1 in sorted(rows):
        e = im.entry(ad)
        info = im.entry_info(e) if e is not None else None
        code = 'code (mov imm32)' if p2 in (0xFC, 0xFD, 0xFE, 0xF8, 0xFA) else 'data/other'
        print('0x%08x -> 0x%08x  %-16s  in function 0x%08x (%s, %d callers)  bytes before: %02x %02x' % (
            ad, v, code, e or 0, ('%d B' % info[1]) if info else '?', info[2] if info else 0, p2, p1))


if __name__ == '__main__':
    main(sys.argv[1:])
