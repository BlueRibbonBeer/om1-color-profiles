#!/usr/bin/env python3
"""Functions that address a setting's slot by displacement (stage 0; read-only).

Some structures are indexed by setting id (the settings mirror: one u16 per id), so a load or store `movhu (ID,A),D`
/ `mov D,(ID,A)` with a 16-bit displacement (FA p d16, p < 0x80) names the id.  The instruction table gives the
instruction boundaries; the displacement is read from the image.  Functions are listed with the ids they name this
way.  (FA p >= 0x80 are (d16,SP), abs16 and immediate forms: not ids.)

    python -I disp.py <img> <id,id,...> [--min N] [--sites] [--range A B]
"""
import struct
import sys

sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import fwidx

# FA p d16 with p < 0x80: the (d16,An) loads and stores (docs/mn10300-isa-spec.md 3.8, layout as F8 0x-7x);
# p >= 0x80 are (d16,SP), abs16 and immediate forms, which name no slot
FORM = {0: 'mov (d,A),D', 1: 'mov D,(d,A)', 2: 'mov (d,A),A', 3: 'mov A,(d,A)', 4: 'movbu (d,A),D', 5: 'movbu D,(d,A)', 6: 'movhu (d,A),D', 7: 'movhu D,(d,A)'}


def main(argv):
    im = fwidx.Img(argv[0])
    ids = [int(x) for x in argv[1].split(',')]
    want = set(ids)
    minn = int(argv[argv.index('--min') + 1]) if '--min' in argv else 1
    sites = '--sites' in argv
    lo, hi = (int(argv[argv.index('--range') + 1], 16), int(argv[argv.index('--range') + 2], 16)) if '--range' in argv else (0, 0xFFFFFFFF)
    b = im.img
    t = im.t
    sel = (t['b0'] == 0xF8) | (t['b0'] == 0xFA)
    idx = __import__('numpy').flatnonzero(sel)
    by = {}
    n = 0
    for i in idx:
        a = int(t['addr'][i])
        if not (lo <= a < hi) or int(t['len'][i]) < 4:
            continue
        p = int(t['b1'][i])
        if t['b0'][i] != 0xFA or p >= 0x80:
            continue
        d = struct.unpack_from('<H', b, a + 2 - fwidx.BASE)[0]
        if d in want:
            n += 1
            e = im.entry(a)
            if e is None:
                continue
            by.setdefault(e, []).append((a, d, FORM[p >> 4]))
    print('%s: %d displacement uses of the wanted ids, in %d functions' % (im.name, n, len(by)))
    for e, uses in sorted(by.items()):
        u = sorted(set(d for _, d, _ in uses))
        if len(u) < minn:
            continue
        info = im.entry_info(e)
        show = (lambda a, d: '%d@%x' % (d, a)) if sites else (lambda a, d: '%d' % d)
        print('%08x %6d B callers %-4d : %s' % (e, info[1], info[2], ' '.join(show(a, d) for a, d, _ in sorted(uses, key=lambda x: x[1]))))


if __name__ == '__main__':
    main(sys.argv[1:])
