"""hexdump.py <addr-hex> <nbytes> [base-main] : dump decoded main block at a runtime address as u32 / u16 / bytes"""
import sys, os, struct
B = 0x60021020
p = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'out-fs1', sys.argv[3] if len(sys.argv) > 3 else 'e14p-base-main.bin')
data = open(p, 'rb').read()
a = int(sys.argv[1], 16); n = int(sys.argv[2], 0)
o = a - B
d = data[o:o + n]
for i in range(0, n, 16):
    w = d[i:i + 16]
    u32 = ' '.join('%08x' % x for x in struct.unpack('<4I', w))
    u16 = ' '.join('%04x' % x for x in struct.unpack('<8H', w))
    asc = ''.join(chr(c) if 32 <= c < 127 else '.' for c in w)
    print('%08x: %s | %s | %s' % (a + i, u32, u16, asc))
