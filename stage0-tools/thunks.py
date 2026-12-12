#!/usr/bin/env python3
"""The settings accessor thunks of a body, with how many call sites each has (stage 0; read-only).

    python -I thunks.py <img> <lo> <hi>       every function entry in [lo, hi) with its size, call sites and the function it calls
"""
import sys

sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import fwidx

im = fwidx.Img(sys.argv[1])
lo, hi = int(sys.argv[2], 16), int(sys.argv[3], 16)
import bisect
k = bisect.bisect_left(im.entries, lo)
while k < len(im.entries) and im.entries[k] < hi:
    e = int(im.entries[k])
    f = im.func(e)
    end = int(f['addr'][-1]) + int(f['len'][-1])
    calls = ', '.join('0x%x' % to for _, to in im.calls_in(e))
    print('%08x  %4d B  %5d sites  calls %s' % (e, end - e, im.ncallers.get(e, 0), calls))
    k += 1
