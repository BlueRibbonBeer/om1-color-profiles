"""For every table region the rebuild will replace, list every 32-bit word in the image that points
INTO the region (base or interior), from outside the region: a pointer into the middle of a table means
the table cannot simply be moved or have rows inserted.

    python interior_refs.py <main_block.bin>
"""
import struct
import sys

img = open(sys.argv[1], 'rb').read()
BASE = 0x60021020
out = sys.stdout.write

REGIONS = [
    ('values111', 0x605e7010, 160), ('values504', 0x605e7274, 160), ('values505', 0x605e7314, 160),
    ('records111', 0x605ecaa8, 2560), ('records504', 0x605ef0e8, 2560), ('records505', 0x605efae8, 2560),
    ('mask_efdc', 0x605aefdc, 160), ('mask_f07c', 0x605af07c, 160), ('mask_f11c', 0x605af11c, 160), ('mask_f1bc', 0x605af1bc, 160), ('mask_f25c', 0x605af25c, 160),
    ('lbl1', 0x6151c2b4, 536), ('lbl2', 0x6151efa4, 536), ('lbl3', 0x615765f4, 536),
    ('ord1', 0x6151da24, 320), ('ord2', 0x6151f9cc, 320), ('ord3', 0x615216f0, 320), ('ord4', 0x61522fe8, 320),
    ('avail2', 0x61600fe8, 320), ('icon', 0x61601588, 320),
    ('page1', 0x614edb30, 540), ('page2', 0x61549c84, 540),
    ('ptbl-label', 0x615182ec, 480), ('ptbl-iconA', 0x61518670, 480), ('ptbl-iconB', 0x615189ec, 480),
    ('car-pm', 0x614fe7f0, 800), ('car-scp', 0x61506c28, 800), ('avail1', 0x605cebfc, 424),
]
# words by value: one pass over the image
index = {}
for o in range(0, len(img) - 3, 1):
    v = struct.unpack_from('<I', img, o)[0]
    if 0x60221020 <= v < 0x62021020:
        index.setdefault(v, []).append(o)

for name, lo, n in REGIONS:
    hi = lo + n
    out('=== %s %s..%s (%d B)\n' % (name, hex(lo), hex(hi), n))
    hits = []
    for a in range(lo, hi):
        for o in index.get(a, ()):
            if lo <= o + BASE < hi:
                continue            # a word inside the region itself
            hits.append((a, o + BASE, img[o - 2:o].hex(), o % 4))
    by_off = {}
    for a, site, pre, al in hits:
        by_off.setdefault(a - lo, []).append((site, pre, al))
    for off in sorted(by_off):
        sites = by_off[off]
        out('   +%4d (%s): %s\n' % (off, hex(lo + off), '  '.join('%s[%s]%s' % (hex(s), p, '' if al == 0 else '(unaligned)') for s, p, al in sites[:6]) + (' ...' if len(sites) > 6 else '')))
    if not hits:
        out('   (no references)\n')
