"""Find the 43 x 44-byte creative preset table in a firmware's descrambled blocks.

    python3 scanpresets.py <dir-with blk_*.bin>

Record (the apply function 0x6053a86d..0x6053a97a): +0 family, +1, +2/+4/+6 u16, +8..+13 bytes (+13 = set),
+14..+37 twelve u16 zones, +38..+43 bytes.
"""
import glob
import struct
import sys

N = 43


def ok_rec(b):
    fam = b[0]
    if fam > 12:
        return False
    zones = struct.unpack_from('<12H', b, 14)
    if any(z > 8 for z in zones):
        return False
    if b[13] > 3:
        return False
    w = struct.unpack_from('<3H', b, 2)
    if any(x > 2000 for x in w):
        return False
    return True


def main(d):
    for f in sorted(glob.glob(d + '/blk_*.bin')):
        data = open(f, 'rb').read()
        key = data.find(struct.pack('<I', 0x31000100))
        found = []
        o = 0
        n = len(data)
        while o + 44 * N <= n:
            if ok_rec(data[o:o + 44]) and ok_rec(data[o + 44 * (N - 1):o + 44 * N]) and ok_rec(data[o + 44 * 20:o + 44 * 21]):
                if all(ok_rec(data[o + 44 * i:o + 44 * (i + 1)]) for i in range(N)):
                    found.append(o)
                    o += 44 * N
                    continue
            o += 4
        print('%s: len=%d key 0x31000100 at %s; tables: %s' % (f.split('/')[-1], n, hex(key) if key >= 0 else 'none', ' '.join(hex(x) for x in found[:10])))
        for t in found[:3]:
            for i in range(N):
                b = data[t + 44 * i:t + 44 * (i + 1)]
                print('  [%2d] fam=%2d b1=%2d u16=%s b8-13=%s zones=%s tail=%s' % (
                    i, b[0], b[1], struct.unpack_from('<3H', b, 2), list(b[8:14]), list(struct.unpack_from('<12H', b, 14)), list(b[38:44])))


if __name__ == '__main__':
    main(sys.argv[1])
