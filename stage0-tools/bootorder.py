#!/usr/bin/env python3
"""The order in which the boot task loads the sections (stage 0; read-only).

    python -I bootorder.py <img> <loader entry>       every call site of the section loader with the section number it
                                                      passes (`mov N,d0` just before), in address order
"""
import struct
import sys

sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import fwidx

im = fwidx.Img(sys.argv[1]); fn = int(sys.argv[2], 16)
rows = []
for s in im.callers(fn):
    i = im.index(s); num = None; ctx = []
    for k in range(i - 1, max(i - 14, 0), -1):
        r = im.t[k]; b0, a = int(r['b0']), int(r['addr'])
        if b0 == 0x80 and num is None:                      # mov imm8,d0
            num = im.img[a + 1 - fwidx.BASE]
        ctx.append(b0)
    e = im.entry(s)
    rows.append((s, num, e))
rows.sort()
by = {}
for s, num, e in rows:
    by.setdefault(e, []).append((s, num))
for e, lst in sorted(by.items(), key=lambda kv: -len(kv[1])):
    info = im.entry_info(e)
    print('from function 0x%08x (%s, %s callers):' % (e, ('%d B' % info[1]) if info else '?', info[2] if info else '?'))
    print('   ' + '  '.join('%s@%x' % ('sec %s' % n if n is not None else '?', s) for s, n in lst))
