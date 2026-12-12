"""scan a RAM range for u16 values (little-endian, 2-byte aligned) and print the words around each hit
    python -I wscan.py <port> <token> <lo> <hi> <v1,v2,...>"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'stage0-tools'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'cp2-tools'))
import omdbg

port, tok = int(sys.argv[1]), sys.argv[2]
lo, hi = int(sys.argv[3], 16), int(sys.argv[4], 16)
vals = [int(x) for x in sys.argv[5].split(',')]
d = omdbg.Dbg(port, tok, 'e146')
needles = {v: v.to_bytes(2, 'little') for v in vals}
hits = []
a = lo
while a < hi:
    b = d.read(a, 0x4000)
    if not isinstance(b, (bytes, bytearray)):
        continue
    for v, nd in needles.items():
        st = b.find(nd)
        while st >= 0:
            off = (a + st) & 1
            if off == 0:
                hits.append((a + st, v))
            st = b.find(nd, st + 1)
    a += 0x4000
print('%d hits' % len(hits))
for addr, v in hits[:80]:
    words = d.u32s((addr - 20) & ~3, 12)
    print('   0x%08x = %5d : %s' % (addr, v, ' '.join('%08x' % (w & 0xffffffff) for w in words)))
d.detach()
