"""Compare the C strings of two decoded firmware blocks; list those matching a regex that exist in only one of them.

    python -I fw_strdiff.py <A.bin> <A_base_hex> <B.bin> <B_base_hex> <regex> [max_per_side] [min_len] [addr_lo_hex addr_hi_hex]
(regex "hist" prints, per 64 KB, how many distinct strings exist in only one image)
Prints the total number of distinct strings in each and in both, then "only in A" and "only in B" (sorted,
at most max_per_side lines of at most 110 characters, with the first occurrence's runtime address and how
often the string's address is referenced as a u32 in its own image).  The reference count is only computed
for the lines that are printed (counting for every string would scan the image tens of thousands of times).
"""
import collections
import re
import struct
import sys

pa, ba, pb, bb = sys.argv[1], int(sys.argv[2], 16), sys.argv[3], int(sys.argv[4], 16)
pat = re.compile(sys.argv[5].encode(), re.I)
mx = int(sys.argv[6]) if len(sys.argv) > 6 else 120
minlen = int(sys.argv[7]) if len(sys.argv) > 7 else 5


def strings(path, base):
    img = open(path, 'rb').read()
    out = {}
    for m in re.finditer(rb'[\x20-\x7e]{%d,}\x00' % minlen, img):
        s = m.group(0)[:-1]
        if s not in out:
            out[s] = m.start() + base
    return out, img


a, ia = strings(pa, ba)
b, ib = strings(pb, bb)
imgs = {'only in A': ia, 'only in B': ib}
print('A %s: %d distinct strings;  B %s: %d distinct;  common: %d' % (pa[-28:], len(a), pb[-28:], len(b), len(set(a) & set(b))))
if sys.argv[5] == 'hist':                 # strings of one image only, counted per 64 KB of address
    onlya, onlyb = set(a) - set(b), set(b) - set(a)
    print('only in A: %d   only in B: %d' % (len(onlya), len(onlyb)))
    bk = collections.defaultdict(lambda: [0, 0])
    for s in onlya:
        bk[a[s] >> 16][0] += 1
    for s in onlyb:
        bk[b[s] >> 16][1] += 1
    print('bucket   onlyA onlyB')
    for k in sorted(bk):
        if bk[k][0] + bk[k][1] >= 8:
            print('%08x  %5d %5d' % (k << 16, bk[k][0], bk[k][1]))
    sys.exit(0)
for name, d in (('only in A', a), ('only in B', b)):
    other = b if d is a else a
    rows = sorted(s for s in d if s not in other and pat.search(s) and (len(sys.argv) < 9 or int(sys.argv[8], 16) <= d[s] < int(sys.argv[9], 16)))
    print('=== %s matching /%s/: %d' % (name, sys.argv[5], len(rows)))
    img = imgs[name]
    for s in rows[:mx]:                      # reference count only for the rows that are printed
        print('  %08x r%-3d %s' % (d[s], img.count(struct.pack('<I', d[s])), s.decode('latin1')[:96]))
