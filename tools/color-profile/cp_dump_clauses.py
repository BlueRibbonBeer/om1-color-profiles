"""Dump ALL 21 rule clauses of rule 0x3b7b with both field orders, and check
each mask's pair order against the stock value list. Exhaustive, no filtering."""
import struct
import sys

sys.path.insert(0, '.')
import e146_pmode_map as M

B = M.BASE
img = open('out-fs1/e143port-patched.bin', 'rb').read()
orig = open('E1439999.blk0.bin', 'rb').read()
out = sys.stdout.write
def at(a): return a - B

cp, cn = struct.unpack_from('<IH', img, M.RULE_REC - B + 4)
out('clause list @%s count %d\n' % (hex(cp), cn))
VALS = M.VALUES
out('stock order: %s\n\n' % VALS)

for j in range(cn):
    o = at(cp + 20 * j)
    w = struct.unpack_from('<5I', img, o)
    w0 = struct.unpack_from('<5I', orig, o)
    # interpretation A (E148 order): ca, cn, ma, mn, tag
    caA, cnA, maA, mnA, tagA = struct.unpack_from('<IIIHH', img, o)
    # interpretation B (E146 order): ca, cn, ma, tag, mn
    caB, cnB, maB, tagB, mnB = struct.unpack_from('<IIIHH', img, o)
    out('[%2d] @%s %s %s\n' % (j, hex(o), ' '.join('%08x' % x for x in w), '(changed)' if w0 != w else ''))
    # try A
    def try_layout(ca, cn_, ma, mn, tag):
        if not (0x605a0000 <= ca < 0x60600000 and 1 <= cn_ <= 8 and 0x605a0000 <= ma < 0x60600000):
            return None
        if mn != 40 and mn != 46:
            return None
        pairs = [struct.unpack_from('<HH', img, at(ma) + 4 * k) for k in range(mn)]
        firsts = [p[0] for p in pairs]
        exp = (VALS + [54, 55, 56, 57, 58, 59])[:mn] if mn == 46 else VALS
        if firsts == exp:
            return ('ORDER-OK', ca, cn_, ma, mn, tag, pairs)
        return ('order?', ca, cn_, ma, mn, tag, firsts[:6])
    rA = try_layout(caA, cnA, maA, mnA, tagA)
    rB = try_layout(caB, cnB, maB, mnB, tagB)
    if rA:
        out('     A(ca,cn,ma,mn,tag): %s cond_ca=%s n=%d mask=%s mn=%d tag=0x%x\n' % (rA[0], hex(rA[1]), rA[2], hex(rA[3]), rA[4], rA[5]))
    if rB:
        out('     B(ca,cn,ma,tag,mn): %s cond_ca=%s n=%d mask=%s mn=%d tag=0x%x\n' % (rB[0], hex(rB[1]), rB[2], hex(rB[3]), rB[4], rB[5]))
    if not rA and not rB:
        out('     neither layout: raw %s\n' % ' '.join('%08x' % x for x in w))
