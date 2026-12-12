#!/usr/bin/env python3
"""The `apply` dispatch table of a body (stage 0; read-only).

apply(id, part, ctx) (e146 0x603e94a4, e147 0x603f34ec): index = id & 0xFF, record 12 bytes = 3 handler pointers
(part 0, 1, 2); the handler runs with a0 = the record, a1 = ctx, d0 = the caller's d2.

    python -I applytab.py <lo> <hi>            both bodies: per id the handlers (e146 | e147) and whether E147's handler has
                                              an instruction-shape counterpart in E146 (and vice versa)
    python -I applytab.py <lo> <hi> --handlers  also print each distinct handler's entry, size and call sites
"""
import struct
import sys

sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import fwidx

TABLES = {'e146': 0x605aa97c, 'e147': 0x605bc548}


def rows(im, lo, hi):
    out = {}
    for sid in range(lo, hi + 1):
        out[sid] = struct.unpack_from('<3I', im.img, TABLES[im.name] - fwidx.BASE + 12 * (sid & 0xFF))
    return out


def main(argv):
    lo, hi = int(argv[0]), int(argv[1])
    e146, e147 = fwidx.Img('e146'), fwidx.Img('e147')
    n6 = {int(a): b for a, b in (l.split() for l in open(fwidx.os.path.join(fwidx.HERE, 'names-e146.tsv')) if len(l.split()) == 2)}
    n7 = {int(a): b for a, b in (l.split() for l in open(fwidx.os.path.join(fwidx.HERE, 'names-e147.tsv')) if len(l.split()) == 2)}
    r6, r7 = rows(e146, lo, hi), rows(e147, lo, hi)
    cache = {}


    def match(src, dst, h):
        if h not in cache:
            tok = src.func_tokens(h)
            if tok is None or len(tok) < 4:
                cache[h] = (None, 0.0)
            else:
                m = fwidx.shape(src, dst, h, K=min(12, len(tok)))
                cache[h] = (m[0][0], m[0][1]) if m else (None, 0.0)
        return cache[h]

    print('id    name (e146 | e147)                                   part-1 handler e146 | e147      counterpart')
    for sid in range(lo, hi + 1):
        a, b = r6[sid], r7[sid]
        if not any(a) and not any(b):
            continue
        same_name = n6.get(sid) == n7.get(sid)
        m7 = match(e147, e146, b[1]) if b[1] else (None, 0)
        print('%4d %-44s %-4s %08x | %08x   %s' % (sid, (n6.get(sid) or '?')[:44], 'same' if same_name else 'DIFF', a[1], b[1],
                                                   ('e147 handler -> e146 0x%08x (share %.2f)' % m7) if m7[0] else 'no counterpart / n/a'))
    if '--handlers' in argv:
        print('\n--- E146 handlers (part 1) for these ids ---')
        seen = {}
        for sid in range(lo, hi + 1):
            h = r6[sid][1]
            if h:
                seen.setdefault(h, []).append(sid)
        for h, ids in sorted(seen.items()):
            info = e146.entry_info(h)
            print('  0x%08x  %4d B  entry 0x%08x  %s' % (h, info[1] if info else -1, e146.entry(h) or 0, ' '.join(str(i) for i in ids)))


if __name__ == '__main__':
    main(sys.argv[1:])
