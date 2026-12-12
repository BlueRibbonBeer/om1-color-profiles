#!/usr/bin/env python3
"""stage 4, build W6: W5 plus the dial direction of the zone value row made the same as every stock row's.

In W5 a +1 detent on the zone value row raised the value (0 -> +1) while on every stock row of this page a +1 detent
lowers it (sharpness 0 -> -1, B&W tint 0 -> 4): the row control steps through the allowed-values list in the order the
settings library hands it out, and the twelve zone arrays are ascending (-5 .. +5).  The fix is data only: the twelve
allowed arrays (0x605fc570 .., 22 bytes each, one per zone, shared by the three sets) are reversed in place.  Each is
pointed at by exactly the three descriptors of its zone (checked below), they have no value table (raw == displayed),
and the stage-1 hook reads raw values: only the stepping order changes.

The cursor row (setting 615) is left alone: its array belongs to the classic Color Creator, where +1 lowers the hue.

    python -I build_w6.py            -> out-fs1/e14p-w6-main.bin (+ /root/fw/e14p-w6-main.bin)
"""
import hashlib
import os
import struct
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
OMS = os.path.dirname(HERE)
B = 0x60021020
SRC = os.path.join(OMS, 'out-fs1', 'e14p-w5-main.bin')
SRC_SHA = 'eb0cac28cdb201f5a30d3a81fda75431b9d1941e90800d56502a61a121002fc5'
FIRST, ZONES = 0x605fc570, 12
ARRAYS = [(FIRST + 22 * k, 22, 2, (921 + k, 933 + k, 945 + k)) for k in range(ZONES)]


def main():
    img = bytearray(open(SRC, 'rb').read())
    if hashlib.sha256(img).hexdigest() != SRC_SHA:
        raise SystemExit('not the W5 main block')
    # every descriptor-shaped record {u16 id, u16 key, u32 *allowed, u32 *values, u16 bytes, u16 esize, u8, u8 type}
    users = {}
    for o in range(0x603b0800 - B, 0x60708120 - B - 20, 2):
        id_, key, allowed, values, nbytes, esize, x, typ = struct.unpack_from('<HHIIHHBB', img, o)
        if 0 < id_ < 2300 and 1 <= esize <= 4 and 2 <= nbytes <= 64 and nbytes % esize == 0 and typ <= 8 \
                and B <= allowed < B + len(img) and values == 0:
            users.setdefault(allowed, {})[id_] = (nbytes // esize, esize)
    for addr, nbytes, esize, ids in ARRAYS:
        u = users.get(addr, {})
        if sorted(u) != sorted(ids):
            raise SystemExit('array 0x%08x is used by %s, expected exactly %s' % (addr, sorted(u), sorted(ids)))
        n = u[ids[0]][0]
        if any(u[i] != (n, esize) for i in ids) or n * esize != nbytes:
            raise SystemExit('the descriptors of %s disagree about their allowed array' % (ids,))
        fmt = '<%dh' % n
        old = list(struct.unpack_from(fmt, img, addr - B))
        if old != list(range(-5, 6)):
            raise SystemExit('array 0x%08x holds %s, expected -5..5' % (addr, old))
        struct.pack_into(fmt, img, addr - B, *reversed(old))
        print('0x%08x (%s): %s -> %s' % (addr, ' '.join(str(i) for i in ids), old, old[::-1]))
    new = bytes(img)
    diff = [i for i, (x, y) in enumerate(zip(open(SRC, 'rb').read(), new)) if x != y]
    allowed = [(a - B, a - B + n) for a, n, e, ids in ARRAYS]
    if any(not any(lo <= i < hi for lo, hi in allowed) for i in diff):
        raise SystemExit('bytes changed outside the twelve arrays')
    out = os.path.join(OMS, 'out-fs1', 'e14p-w6-main.bin')
    open(out, 'wb').write(new)
    print('main block %s  sha256 %s  (%d bytes differ from W5)' % (out, hashlib.sha256(new).hexdigest(), len(diff)))
    subprocess.run(['wsl', '-u', 'root', '--', 'bash', '-c',
                    'cp /mnt/c/Users/Administrator/Desktop/OMS/out-fs1/e14p-w6-main.bin /root/fw/e14p-w6-main.bin'], check=True)


if __name__ == '__main__':
    main()
