"""desc.py : dump the E146 creative descriptor table (0x605a3f94, 36 B x N) and look for the analogous table in E147"""
import os, struct
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'out-fs1')
b = open(os.path.join(R, 'e14p-base-main.bin'), 'rb').read()
e = open(os.path.join(R, 'e147-main.bin'), 'rb').read()
B = 0x60021020
def u8(d, a, n=1): return d[a - B:a - B + n][0] if n == 1 else d[a - B:a - B + n]
def u16(d, a): return struct.unpack_from('<H', d, a - B)[0]
def u32(d, a): return struct.unpack_from('<I', d, a - B)[0]
T = 0x605a3f94
print('E146 descriptor table @%08x' % T)
for k in range(36):
    a = T + 36 * k
    r = b[a - B:a - B + 36]
    print('%2d %08x: fam=%3d b1=%3d props=%s b8-12=%s fn=%08x tail=%s' % (
        k, a, r[0], r[1], ['%5d' % struct.unpack_from('<H', r, o)[0] for o in (2, 4, 6, 12, 16, 20, 24, 28)],
        list(r[8:13]), struct.unpack_from('<I', r, 32)[0], r[13:14].hex()))
# search E147 for the same first record bytes (first 8 bytes of record 0) to locate E147's table
key = b[T - B:T - B + 8]
i = 0
while True:
    i = e.find(key, i)
    if i < 0: break
    print('E147: same first 8 bytes at %08x' % (i + B)); i += 1
