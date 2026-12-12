"""strs.py <start-hex> <end-hex> : printable strings with runtime addresses from the base main block"""
import sys, os, re
p = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'out-fs1', 'e14p-base-main.bin')
data = open(p, 'rb').read()
B = 0x60021020
s, e = int(sys.argv[1], 16), int(sys.argv[2], 16)
for m in re.finditer(rb'[\x20-\x7e]{3,}', data[s - B:e - B]):
    print('%08x: %s' % (s + m.start(), m.group().decode('ascii')))
