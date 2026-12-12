"""Find every occurrence (code immediates and data tables) of given property ids in the base main block.
    python -I propfind.py id [id...]
"""
import sys
B = 0x60021020
data = open('/mnt/c/Users/Administrator/Desktop/OMS/out-fs1/e14p-base-main.bin', 'rb').read() if False else None
import os
p = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'out-fs1', 'e14p-base-main.bin')
data = open(p, 'rb').read()
for a in sys.argv[1:]:
    v = int(a)
    b4 = v.to_bytes(4, 'little'); b2 = v.to_bytes(2, 'little')
    out4 = []; i = 0
    while True:
        i = data.find(b4, i)
        if i < 0: break
        out4.append('%08x%s' % (i + B, '' if i % 4 == 0 else ''))
        i += 1
    out2 = []; i = 0
    while True:
        i = data.find(b2, i)
        if i < 0: break
        if i % 2 == 0 and (i == 0 or data[i-2:i] != b'\x00\x00' or data[i+2:i+4] != b'\x00\x00'):
            out2.append('%08x' % (i + B))
        i += 1
    print('%d: 32-bit x%d: %s' % (v, len(out4), ' '.join(out4)))
    print('%d: 16-bit x%d (even offsets, not inside a 32-bit zero-extended form): %s' % (v, len(out2), ' '.join(out2[:60])))
