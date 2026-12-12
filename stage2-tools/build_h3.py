#!/usr/bin/env python3
"""stage 2, build H3: H2 plus the dial direction of the profiles' rows made the same as the stock rows'.

On the camera (H2): every new row works, but its dial runs the other way from the stock pages' rows.  Cause, found in
the simulator: a row's control steps through a list of the setting's allowed values in the order the settings library
hands them out, and for the stock family settings (118, 117, 126, 127, 128, 129 ...) that list is the allowed array
REVERSED (sharpness: 2, 1, 0, -1, -2), while for the profiles' settings (903 ..., 968 ..., 978 ..., 981 ...) it is
the allowed array as it is (-2, -1, 0, 1, 2).  Same item, same dial detent, opposite step.

The fix is data only: the six allowed arrays the eighteen settings use (three sets share each) are reversed in
place, so the lists come out the way the stock rows' do:
    0x605fc548 (903 904 905, sharpness)  [-2 -1 0 1 2] -> [2 1 0 -1 -2]
    0x605fc55c (906 907 908, contrast)   idem
    0x605fc552 (968 969 970, sharpness)  idem
    0x605fc566 (971 972 973, contrast)   idem
    0x605fc380 (978 979 980, colour)     [0 1 2 3 4] -> [4 3 2 1 0]
    0x605fc377 (981 982 983, filter)     [5 0 1 2 3 6 7 8 4] -> [4 8 7 6 3 2 1 0 5]
None of the six is pointed at by any other setting (checked below).  The stored values do not change: an allowed
array is a set, the descriptors have no value table (raw == displayed), and every read of these settings goes by
raw value (the stage-1 hook reads raw).  Only the order in which a row's control steps changes.

    python -I build_h3.py            -> out-fs1/e14p-h3-main.bin (+ /root/fw/e14p-h3-main.bin)
"""
import hashlib
import os
import struct
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OMS = os.path.dirname(HERE)
B = 0x60021020
SRC = os.path.join(OMS, 'out-fs1', 'e14p-h2-main.bin')
SRC_SHA = '010012e0e3823292b8a14dbcb42bfdaefe7fab4837c36a388ef5b59c33aba47a'
# (array address, element size, the ids whose descriptor must point at it, and nothing else may)
ARRAYS = [
    (0x605fc548, 2, (903, 904, 905)),
    (0x605fc55c, 2, (906, 907, 908)),
    (0x605fc552, 2, (968, 969, 970)),
    (0x605fc566, 2, (971, 972, 973)),
    (0x605fc380, 1, (978, 979, 980)),
    (0x605fc377, 1, (981, 982, 983)),
]


def main():
    img = bytearray(open(SRC, 'rb').read())
    if hashlib.sha256(img).hexdigest() != SRC_SHA:
        raise SystemExit('not the H2 main block')
    # every descriptor-shaped record {u16 id, u16 key, u32 *allowed, u32 *values, u16 bytes, u16 esize, u8, u8 type}
    users = {}
    for o in range(0x603b0800 - B, 0x60708120 - B - 20, 2):
        id_, key, allowed, values, nbytes, esize, x, typ = struct.unpack_from('<HHIIHHBB', img, o)
        if 0 < id_ < 2300 and 1 <= esize <= 4 and 2 <= nbytes <= 64 and nbytes % esize == 0 and typ <= 8 \
                and B <= allowed < B + len(img) and allowed in [a for a, _, _ in ARRAYS] and values == 0:
            users.setdefault(allowed, {})[id_] = (nbytes // esize, esize)
    for addr, esize, ids in ARRAYS:
        u = users.get(addr, {})
        if sorted(u) != sorted(ids):
            raise SystemExit('array 0x%08x is used by %s, expected exactly %s' % (addr, sorted(u), sorted(ids)))
        n = u[ids[0]][0]
        for i in ids:
            if u[i] != (n, esize):
                raise SystemExit('the descriptors of %s disagree about their allowed array' % (ids,))
        fmt = {1: '<%db', 2: '<%dh'}[esize] % n
        old = list(struct.unpack_from(fmt, img, addr - B))
        new = list(reversed(old))
        if old == new:
            raise SystemExit('array 0x%08x is already symmetric: %s' % (addr, old))
        struct.pack_into(fmt, img, addr - B, *new)
        print('0x%08x (%s): %s -> %s' % (addr, ' '.join(str(i) for i in ids), old, new))
    new = bytes(img)
    diff = [i for i, (x, y) in enumerate(zip(open(SRC, 'rb').read(), new)) if x != y]
    allowed = [(a - B, a - B + n * e) for a, e, ids in ARRAYS for n in [users[a][ids[0]][0]]]
    if any(not any(lo <= i < hi for lo, hi in allowed) for i in diff):
        raise SystemExit('bytes changed outside the six arrays')
    out = os.path.join(OMS, 'out-fs1', 'e14p-h3-main.bin')
    open(out, 'wb').write(new)
    print('main block %s  sha256 %s  (%d bytes differ from H2)' % (out, hashlib.sha256(new).hexdigest(), len(diff)))
    subprocess.run(['wsl', '-u', 'root', '--', 'bash', '-c',
                    'cp /mnt/c/Users/Administrator/Desktop/OMS/out-fs1/e14p-h3-main.bin /root/fw/e14p-h3-main.bin'], check=True)


if __name__ == '__main__':
    main()
