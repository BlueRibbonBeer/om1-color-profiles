#!/usr/bin/env python3
"""The functions of an image that name setting ids in a range (stage 0; read-only).

Every mov / cmp / add of an id in [lo, hi] (imm8 or imm16, any register: fwscan.py's forms) is mapped to the function
holding it (fwidx.py's entries); a function is listed with its ids.  Hits inside data tables land in "no entry" or in a
stray entry with no callers, which the caller count tells from code.

    python -I who.py <img> <lo> <hi> [--min N] [--ids a,b,c] [--max N]
    --ids:   only these ids (a list) instead of the range
    --min N: only functions naming at least N distinct ids
    --max N: print at most N functions
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fwidx
import fwscan

img_name, lo, hi = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
args = sys.argv[4:]
only = [int(x) for x in args[args.index('--ids') + 1].split(',')] if '--ids' in args else None
minn = int(args[args.index('--min') + 1]) if '--min' in args else 1
maxn = int(args[args.index('--max') + 1]) if '--max' in args else 400
im = fwidx.Img(img_name)
b = im.img
forms = fwscan.forms(['mov', 'cmp', 'add'], ['d0', 'd1', 'd2', 'd3', 'a0', 'a1', 'a2', 'a3'])
ids = only if only else list(range(lo, hi + 1))
hits = fwscan.scan(b, ids, ['mov', 'cmp', 'add'], ['d0', 'd1', 'd2', 'd3', 'a0', 'a1', 'a2', 'a3'], fwidx.BASE)
by = {}
for a, v, form, raw in hits:
    e = im.entry(a)
    if e is None:
        continue
    by.setdefault(e, {}).setdefault(v, []).append((a, form))
rows = []
for e, d in by.items():
    info = im.entry_info(e)
    rows.append((e, info[1], info[2], d))
rows.sort()
print('%s: %d id hits, %d functions' % (img_name, len(hits), len(rows)))
for e, size, nc, d in rows:
    if len(d) < minn:
        continue
    if maxn <= 0:
        break
    maxn -= 1
    print('%08x %6d B  callers %-4d ids %s' % (e, size, nc, ' '.join('%d%s' % (i, '' if len(x) == 1 else 'x%d' % len(x)) for i, x in sorted(d.items()))))
