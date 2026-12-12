#!/usr/bin/env python3
"""stage 3, fix 4: feed the engine the Color Creator raw (9) for the color profiles.

Root cause of 'adjusting the wheel changes nothing': E146's engine consumes the 12
color zones (909-920) only through the Color Creator pipeline, i.e. engine raw 9 --
the one raw whose zone->prop sync (0x60a858a3/0x60a8589b) and capture flow are
stock-proven.  fix3's raws 54-56 are real-machine stable but the engine treats them
as a plain mode: zone values written by the wheel never reach the image.  Values
persist (user-verified) -- only the consumption is missing.

Change on top of fix3, nothing else:
  records rows 40-42 (UI 54-56): w0 54/55/56 -> 9   (all three arrays)
The rows keep w2 = 1/2/3, so the matcher still tells CP1/2/3 apart (row 8 = stock
Color Creator shares raw 9 with w2 = 0 -- no collision, cf. PITFALLS #81).
Mono rows 43-45 keep raw 5.  Engine sees: CP1/2/3 = CC engine mode + each set's
zones in 909-920 (written by hook_a at mode entry and by the wheel's sync).

    python -I build_fix4.py
"""
import hashlib
import os
import struct

HERE = os.path.dirname(os.path.abspath(__file__))
OMS = os.path.dirname(HERE)
SRC = os.path.join(OMS, 'out-fs1', 'e14p-wheel-fix4-main.bin') if False else os.path.join(OMS, 'out-fs1', 'e14p-wheel-fix3-main.bin')
DST = os.path.join(OMS, 'out-fs1', 'e14p-wheel-fix4-main.bin')
BASE = 0x60021020
RECS = (0x6002a800, 0x6002b500, 0x6002c200)


def main():
    data = bytearray(open(SRC, 'rb').read())
    if hashlib.sha256(bytes(data)).hexdigest() != '0ee73885546a12bd054d48ef38eb74cb126dba4ea1583526fd81fdd895dca377':
        raise SystemExit('not the fix3 main block')
    for ra in RECS:
        for row, val, oldraw in ((40, 54, 54), (41, 55, 55), (42, 56, 56)):
            at = ra - BASE + 64 * row
            vt = struct.unpack_from('<I', data, ra - 0x100 - BASE + 4 * row)[0]
            cur = struct.unpack_from('<4I', data, at)
            n = row - 39
            want = (oldraw, 0, n, 0)
            if vt != val or cur[:4] != want:
                raise SystemExit('rec 0x%08x row %d: vt %s rec %s' % (ra, row, vt, cur[:4]))
            struct.pack_into('<4I', data, at, 9, 0, n, 0)
            print('rec 0x%08x row %d (value %d): w0 %d -> 9' % (ra, row, val, oldraw))
    out = bytes(data)
    open(DST, 'wb').write(out)
    print('wrote %s\n  sha256 %s' % (DST, hashlib.sha256(out).hexdigest()))


if __name__ == '__main__':
    main()
