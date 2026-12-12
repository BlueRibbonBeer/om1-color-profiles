"""Read (and optionally patch) the new rule masks on a live instance.
    python masks.py <port> <token> [value:mapped ...]     (pairs are {u16 value, u16 mapped})"""
import struct, sys
sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import om
c = om.Client(int(sys.argv[1]), sys.argv[2])
patch = dict(tuple(int(x, 10) for x in a.split(':')) for a in sys.argv[3:])
VALS = [7, 0, 1, 2, 5, 3, 6, 28, 21, 29, 30, 9, 31, 32, 11, 33, 34, 35, 36, 37, 38, 39, 40, 41, 16, 42, 43, 44, 45, 46, 47, 48, 49, 50, 51, 52, 53, 61, 62, 54, 55, 56, 57, 58, 59, 63]
for a in (0x605cebfc, 0x605cecb4, 0x614edb30, 0x61600fe8, 0x61601588):
    b = bytearray(c.read(a, 184))
    pairs = dict(struct.unpack_from('<HH', b, 4 * k) for k in range(46))
    kind = 'identity' if pairs[29] == 29 else ('all->1' if pairs[21] == 1 and pairs[7] == 1 and pairs[0] == 1 else ('iEnh->1' if pairs[7] == 1 else 'partial'))
    for v, m in patch.items():
        if v in pairs:
            struct.pack_into('<HH', b, 4 * VALS.index(v), v, m)
    if patch:
        r = c.dbg({'op': 'write', 'addr': hex(a), 'hex': bytes(b).hex()})
        assert r.get('ok'), r
    pairs = dict(struct.unpack_from('<HH', b, 4 * k) for k in range(46))
    print('%s %-9s 7>%d 2>%d 3>%d 21>%d 29>%d 63>%d | 54>%d 55>%d 57>%d 58>%d' % (hex(a), kind, pairs[7], pairs[2], pairs[3], pairs[21], pairs[29], pairs[63], pairs[54], pairs[55], pairs[57], pairs[58]))
