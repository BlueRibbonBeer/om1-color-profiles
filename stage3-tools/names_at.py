import sys, os
p = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'out-fs1', 'e14p-base-main.bin')
data = open(p, 'rb').read(); B = 0x60021020
for a in sys.argv[1:]:
    v = int(a); o = v - B
    s = data[o:o + 40].split(b'\0')[0].decode('ascii', 'replace')
    print('%d 0x%08x: %r' % (v, v, s))
