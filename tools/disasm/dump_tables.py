import sys, struct
data = open('E1439999.blk0.bin', 'rb').read()
BASE = 0x60021020

# 值映射表(设置 111 的 values):40 × 64B @ 0x605e7010
T = 0x605e7010 - BASE
sys.stdout.write('=== values table @0x605e7010 (40x64) ===\n')
for i in range(40):
    rec = data[T + 64 * i: T + 64 * i + 64]
    w = struct.unpack_from('<16I', rec)
    nz = [(j, hex(x)) for j, x in enumerate(w) if x]
    sys.stdout.write('[%2d] nz=%s\n' % (i, nz))
