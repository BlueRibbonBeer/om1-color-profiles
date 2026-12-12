"""Exhaustive scan: every table in the main block whose first 40 rows (any stride 1..160, key u8/u16/u32)
hold the stock picture-mode value list in order.

    python find_all_tables2.py <main_block.bin>
"""
import re
import struct
import sys

img = open(sys.argv[1], 'rb').read()
BASE = 0x60021020
VALUES = [7, 0, 1, 2, 5, 3, 6, 28, 21, 29, 30, 9, 31, 32, 11, 33, 34, 35, 36, 37,
          38, 39, 40, 41, 16, 42, 43, 44, 45, 46, 47, 48, 49, 50, 51, 52, 53, 61, 62, 63]
out = sys.stdout.write
hits = []


def refs(addr):
    needle = struct.pack('<I', addr)
    r, j = [], 0
    while True:
        j = img.find(needle, j)
        if j < 0:
            break
        r.append((j + BASE, img[j - 2:j].hex()))
        j += 1
    return r


for keyw in (1, 2, 4):
    if keyw == 1:
        key = lambda v: bytes([v])
    elif keyw == 2:
        key = lambda v: struct.pack('<H', v)
    else:
        key = lambda v: struct.pack('<I', v)
    for s in range(keyw, 161):
        pat = re.compile(re.escape(key(7)) + b'.' * (s - keyw) + re.escape(key(0)) + b'.' * (s - keyw) + re.escape(key(1)), re.DOTALL)
        for m in pat.finditer(img):
            o = m.start()
            if o + s * 40 > len(img):
                continue
            if keyw == 1:
                vals = list(img[o:o + 40]) if s == 1 else None
            elif keyw == 2:
                vals = [struct.unpack_from('<H', img, o + k * s)[0] for k in range(40)]
            else:
                vals = [struct.unpack_from('<I', img, o + k * s)[0] for k in range(40)]
            if vals != VALUES:
                continue
            hits.append((o + BASE, s, keyw, o))

# drop hits that are the same table seen with a different (smaller) stride or key width: keep, per start,
# only the largest key width and then the smallest stride that yields a distinct table start
starts = {}
for a, s, kw, o in hits:
    starts.setdefault(a, []).append((kw, s))
out('%d distinct table starts keyed by the 40-value list\n' % len(starts))
for a in sorted(starts):
    forms = sorted(starts[a], key=lambda t: (-t[0], t[1]))
    kw, s = forms[0]
    o = a - BASE
    out('table @%s  stride %2d key u%d   (also matches: %s)\n' % (hex(a), s, kw, ' '.join('s%d/u%d' % (x[1], x[0]) for x in forms[1:5])))
    out('    first rows raw: %s | %s\n' % (img[o:o + s].hex(), img[o + s:o + 2 * s].hex()))
    for ra, pre in refs(a):
        if not (o <= ra - BASE < o + s * 40):
            out('    ref @%s pre=%s\n' % (hex(ra), pre))
