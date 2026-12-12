"""hdfile.py <file> <offset-hex> <nbytes> : raw hex dump of a file region (u32 + ascii)"""
import sys, struct
f, o, n = sys.argv[1], int(sys.argv[2], 16), int(sys.argv[3], 0)
with open(f, 'rb') as fh:
    fh.seek(o); d = fh.read(n)
base = o
for i in range(0, len(d), 16):
    w = d[i:i + 16]
    u32 = ' '.join('%08x' % x for x in struct.unpack('<%dI' % (len(w) // 4), w[:len(w) // 4 * 4]))
    asc = ''.join(chr(c) if 32 <= c < 127 else '.' for c in w)
    print('%08x: %-36s | %s' % (base + i, u32, asc))
