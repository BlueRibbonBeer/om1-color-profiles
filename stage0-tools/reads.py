#!/usr/bin/env python3
"""What each function reads (or writes) through a settings accessor thunk (stage 0; read-only).

At every call site of the thunk, the instruction just before it that loads d0 with an immediate names the setting id
(the getter takes the id in d0; the value-path setter takes d0 = id, d1 = value).  Sites are grouped by the function
holding them.

    python -I reads.py <img> [--fn 0x...] [--ids a,b,...] [--lo N --hi N] [--sites]
    default thunk: the getter (e146 0x603e63fb, e147 0x603f0111, e143 0x603e59cb); --fn names another
"""
import struct
import sys

sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import fwidx

GETTER = {'e146': 0x603e63fb, 'e146cp2': 0x603e63fb, 'e147': 0x603f039d, 'e143': 0x603e59cb}


def id_before(im, site):
    """the immediate the instruction feeding d0 before `site` loads, or None"""
    i = im.index(site)
    if i <= 0:
        return None, None
    prev = im.t[i - 1]
    a, b0, b1 = int(prev['addr']), int(prev['b0']), int(prev['b1'])
    if b0 == 0x2C:
        return struct.unpack_from('<H', im.img, a + 1 - fwidx.BASE)[0], a
    if b0 == 0x80:
        return im.img[a + 1 - fwidx.BASE], a
    # one more back (a mov Rm,d0 between: not an immediate) -> give up
    return None, None


def main(argv):
    im = fwidx.Img(argv[0])
    fn = GETTER[im.name]
    if '--fn' in argv:
        fn = int(argv[argv.index('--fn') + 1], 16)
    ids = [int(x) for x in argv[argv.index('--ids') + 1].split(',')] if '--ids' in argv else None
    lo, hi = (int(argv[argv.index('--lo') + 1]), int(argv[argv.index('--hi') + 1])) if '--lo' in argv else (0, 65535)
    sites = '--sites' in argv
    rows = []
    for s in im.callers(fn):
        v, at = id_before(im, s)
        if v is None or not (lo <= v <= hi) or (ids is not None and v not in ids):
            continue
        e = im.entry(s)
        info = im.entry_info(e) if e is not None else (None, 0, 0)
        rows.append((e if e is not None else -1, info[1], info[2], s, v))
    by = {}
    for e, size, nc, s, v in rows:
        by.setdefault((e, size, nc), []).append((s, v))
    print('%s: thunk 0x%08x, %d call sites, %d read the wanted ids, in %d functions' % (im.name, fn, len(im.callers(fn)), len(rows), len(by)))
    for (e, size, nc), sv in sorted(by.items(), key=lambda kv: (kv[0][0] & 0x7fffffff)):
        show = (lambda s, v: '%d@%x' % (v, s)) if sites else (lambda s, v: '%d' % v)
        print('%08x %6d B callers %-4d : %s' % (e, size, nc, ' '.join(show(s, v) for s, v in sorted(sv, key=lambda x: x[1]))))


if __name__ == '__main__':
    main(sys.argv[1:])
