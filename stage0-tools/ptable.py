#!/usr/bin/env python3
"""The pointer words around an address, each named by the function it points into (stage 0; read-only).

    python -I ptable.py <img> <addr> [<addr> ...] [--back N] [--fwd N]
"""
import struct
import sys

sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import fwidx


def main(argv):
    im = fwidx.Img(argv[0])
    back = int(argv[argv.index('--back') + 1], 0) if '--back' in argv else 0x40
    fwd = int(argv[argv.index('--fwd') + 1], 0) if '--fwd' in argv else 0x40
    skip = set()
    for k in ('--back', '--fwd'):
        if k in argv:
            skip.add(argv.index(k) + 1)
    for x in [a for i, a in enumerate(argv) if i > 0 and i not in skip and not a.startswith('--')]:
        a = int(x, 16)
        print('--- 0x%08x ---' % a)
        lo = (a - back) & ~3
        for ad in range(lo, a + fwd, 4):
            v = struct.unpack_from('<I', im.img, ad - fwidx.BASE)[0]
            note = ''
            if fwidx.BASE <= v < fwidx.BASE + len(im.img):
                if im.index(v) >= 0:
                    e = im.entry(v)
                    info = im.entry_info(v)
                    note = '-> code 0x%08x' % v + ('' if e == v else ' (inside function 0x%08x)' % e) + ', %s callers' % (info[2] if info else '?')
                else:
                    note = '-> 0x%08x' % v
            print('   %s 0x%08x: 0x%08x  %s' % ('>' if ad == a else ' ', ad, v, note))


if __name__ == '__main__':
    main(sys.argv[1:])
