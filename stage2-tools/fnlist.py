"""list the function entries in a range of an image: entry, size, callers count
    python -I fnlist.py <img> <lo> <hi>
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'stage0-tools'))
import fwidx

im = fwidx.Img(sys.argv[1])
lo, hi = int(sys.argv[2], 0), int(sys.argv[3], 0)
k = im.entries.searchsorted(lo)
rows = []
while k < len(im.entries) and int(im.entries[k]) < hi:
    e = int(im.entries[k])
    ent, size, n = im.entry_info(e)
    rows.append((e, size, n))
    k += 1
for e, size, n in rows:
    print('0x%08x %5d %4d' % (e, size, n))
print('%d entries' % len(rows))
