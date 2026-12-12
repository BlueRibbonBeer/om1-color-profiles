#!/usr/bin/env python3
"""Every apply call of a function, with the handler the context table gives it (stage 0; read-only).

Two dispatchers (e146: A 0x603e94a4, B 0x603e94bd; e147: A 0x603f34ec, B 0x603f3505):
    A(d0 = ctx, d1 = part, a0 = id) -> handler = ctxTAB[ctx & 0xFF].h[part]; handler(a0 = &record, d0 = id) returns
    d0 = the next ctx (the caller saves it with `mov d0,(N,sp)`); B(d0 = ctx, d1 = part, a0 = id) likewise on its own
    table, the handler also getting a1 = part, and returns 0.
Each record is 12 bytes: three handler pointers (parts 0, 1, 2).

    python -I applies.py <img> <function entry> [...]        call sites with ctx, part, id and handler
    python -I applies.py <img> --summarize <function entry>   id -> (ctx, part, handler) once each
"""
import struct
import sys

sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import fwidx

DISP = {'e146': {'A': (0x603e94a4, 0x605aa97c), 'B': (0x603e94bd, 0x605aa994)}, 'e146cp2': {'A': (0x603e94a4, 0x605aa97c), 'B': (0x603e94bd, 0x605aa994)},
        'e147': {'A': (0x603f34ec, 0x605bc548), 'B': (0x603f3505, 0x605bc548 + 24)}}
D16 = {0xBC: 0, 0xBD: 1, 0xBE: 2, 0xBF: 3}          # F8 B8+4n: MOVBU (d8,SP),Dn; BC-BF: MOVHU (d16,SP),Dn -- read from the ISA table
SP8 = {0x58: 0, 0x59: 1, 0x5A: 2, 0x5B: 3}          # MOV (d8,SP),Dn


def valid(im, h):
    return h is not None and fwidx.BASE <= h < fwidx.BASE + len(im.img) and im.index(h) >= 0


def handler(im, which, ctx, part):
    if ctx is None or part is None or part > 2 or ctx > 255:
        return None
    return struct.unpack_from('<I', im.img, DISP[im.name][which][1] - fwidx.BASE + 12 * ctx + 4 * part)[0]


def applies(im, e):
    """[(site, which, ctx, ctxsrc, part, id)]"""
    out = []
    for at, to in im.calls_in(e):
        which = next((w for w, (fn, _) in DISP[im.name].items() if fn == to), None)
        if which is None:
            continue
        i = im.index(at)
        ctx = part = id_ = None
        src = '?'
        for k in range(i - 1, max(i - 8, 0), -1):
            r = im.t[k]
            b0, b1, a = int(r['b0']), int(r['b1']), int(r['addr'])
            img = im.img
            if id_ is None and b0 == 0x24:
                id_ = struct.unpack_from('<H', img, a + 1 - fwidx.BASE)[0]
            elif id_ is None and b0 == 0x90:
                id_ = img[a + 1 - fwidx.BASE]
            elif part is None and b0 == 0x85:
                part = img[a + 1 - fwidx.BASE]
            elif ctx is None and b0 in (0x80, 0xA0):
                ctx = img[a + 1 - fwidx.BASE] if b0 == 0x80 else img[a + 1 - fwidx.BASE]
                src = 'imm'
            elif ctx is None and b0 in SP8:
                ctx, src = 'sp%d' % img[a + 1 - fwidx.BASE], 'local'
            elif ctx is None and b0 == 0xF8 and b1 in D16:
                ctx, src = 'sp%d' % struct.unpack_from('<H', img, a + 2 - fwidx.BASE)[0], 'local'
            if ctx is not None and part is not None and id_ is not None:
                break
        out.append((at, which, ctx, src, part, id_))
    return out


def main(argv):
    im = fwidx.Img(argv[0])
    summarize = '--summarize' in argv
    for x in [a for a in argv[1:] if not a.startswith('--')]:
        e = int(x, 16)
        rows = applies(im, e)
        print('== %s function 0x%08x: %d apply calls' % (im.name, e, len(rows)))
        seen = {}
        for at, which, ctx, src, part, id_ in rows:
            cv = ctx if isinstance(ctx, int) else None
            h = handler(im, which, cv, part)
            if summarize:
                seen.setdefault((id_, which), set()).add((ctx, part, '0x%08x' % h if h is not None else None, valid(im, h)))
                continue
            print('   %08x  %s(ctx=%-6s part=%-4s id=%-5s) -> %s%s' % (at, which, ctx, part, id_, '0x%08x' % h if h is not None else None, '' if valid(im, h) else '   <-- not a code address'))
        if summarize:
            for (id_, which), v in sorted(seen.items(), key=lambda kv: (kv[0][1], kv[0][0] or 0)):
                for ctx, part, h, ok in sorted(v, key=str):
                    print('   id %-5s %s  ctx=%-8s part=%s -> %s%s' % (id_, which, ctx, part, h, '' if ok else '   <-- not a code address'))


if __name__ == '__main__':
    main(sys.argv[1:])
