"""Check the applied image's rule masks directly (cp_apply printed 0 extended)."""
import struct
import sys

sys.path.insert(0, '.')
import e146_pmode_map as M

B = M.BASE
img = open('out-fs1/e14p-cp-main.bin', 'rb').read()
orig = open('out-fs1/e143port-patched.bin', 'rb').read()
out = sys.stdout.write

cp, cn = struct.unpack_from('<IH', orig, M.RULE_REC - B + 4)
out('rule clause list @%s, %d clauses\n' % (hex(cp), cn))
for j in range(cn):
    ca = cp + 20 * j
    o = ca - B
    cond_p0, n0, mp0, mn0, tag0 = struct.unpack_from('<IIIHH', orig, o)
    cond_p1, n1, mp1, mn1, tag1 = struct.unpack_from('<IIIHH', img, o)
    changed = orig[o:o + 20] != img[o:o + 20]
    mark = '  <== CHANGED' if changed else ''
    out('[%2d] @%s cond=%s n=%d  mask %s->%s  n %d->%d  tag 0x%04x%s\n' % (
        j, hex(ca), hex(cond_p1), n1, hex(mp0), hex(mp1), mn0, mn1, tag1, mark))
    if mn1 == 46:
        pairs = [struct.unpack_from('<HH', img, mp1 - B + 4 * k) for k in range(46)]
        d = dict(pairs)
        out('       values: %s\n' % [p[0] for p in pairs])
        out('       54..59 -> %s   (Vivid=idx2 maps %d, Monotone=idx5 maps %d)\n' % (
            [d[v] for v in (54, 55, 56, 57, 58, 59)], d[1], d[5]))
        cond = [struct.unpack_from('<HH', img, cond_p1 - B + 4 * k) for k in range(n1)]
        out('       cond: %s\n' % cond)
