"""ptrfind.py <addr-hex> [...] : find 32-bit little-endian pointers to runtime addresses in the base main block"""
import sys, os, struct
p = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'out-fs1', 'e14p-base-main.bin')
data = open(p, 'rb').read()
B = 0x60021020
for a in sys.argv[1:]:
    v = int(a, 16); b = struct.pack('<I', v)
    out = []; i = 0
    while True:
        i = data.find(b, i)
        if i < 0: break
        out.append('%08x' % (i + B)); i += 1
    print('%s <- %s' % (a, ' '.join(out[:30]) if out else '(none)'))
