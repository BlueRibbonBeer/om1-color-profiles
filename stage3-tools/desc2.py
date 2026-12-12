"""desc2.py : locate the creative descriptor table in E147 and dump it; plus E146's CC descriptor function"""
import os, struct, sys
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'out-fs1')
e = open(os.path.join(R, 'e147-main.bin'), 'rb').read()
B = 0x60021020
key = bytes.fromhex('090000000000') + struct.pack('<H', 59409)
i = 0; hits = []
while True:
    i = e.find(key, i)
    if i < 0: break
    hits.append(i + B); i += 1
print('E147 hits for CC descriptor head:', ['%08x' % h for h in hits])
for h in hits:
    for k in range(-1, 18):
        a = h + 36 * k
        r = e[a - B:a - B + 36]
        print('%2d %08x: fam=%3d b1=%3d props=%s b8-12=%s fn=%08x' % (
            k, a, r[0], r[1], ['%5d' % struct.unpack_from('<H', r, o)[0] for o in (2, 4, 6, 12, 16, 20, 24, 28)],
            list(r[8:13]), struct.unpack_from('<I', r, 32)[0]))
