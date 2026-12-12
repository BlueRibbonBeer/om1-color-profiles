#!/usr/bin/env python3
"""stage 2, probe build H0 (simulator only, NOT for the camera): does the picture-mode page accept arbitrary item ids?

The Monochrome page's row list (value 3 -> 0x614ff8cc, 6 items) is pointed at a new 10-item list whose tail mixes
items that may or may not exist: 984 (MODE_MONOCHROME_CREATOR_LEVEL, the effective level), 921 (a colour set-1
sector), 909 (a colour effective sector), 866.  Nothing else changes: no code hook, no settings hook.

    python -I build_h0.py            -> out-fs1/e14p-h0-main.bin (main block only; the container is not made)

The point is to read, in the simulator, what setting id the page hands to the row-edit function for each row
(0x60b7c5fa's d0) and whether the rows can be reached at all; the screen is not needed for that.
"""
import hashlib
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OMS = os.path.dirname(HERE)
B = 0x60021020
SRC = os.path.join(OMS, 'out-fs1', 'e14p-cp3g-main.bin')
CASE3 = 0x611ae249                 # value 3 (Monochrome) case: mov 0x614ff8cc,a3 ; mov 6,d0 ; bra
CASE3_ORIG = bytes.fromhex('fc df cc f8 4f 61 80 06')
LIST_OLD = 0x614ff8cc
LIST_NEW = 0x61606368              # section 7's tail cave (716 bytes, all 0xFF, no references)
ITEMS = [111, 7, 8, 130, 131, 105, 984, 921, 909, 866]


def main(argv):
    global ITEMS
    if argv:
        ITEMS = [int(x) for x in argv]
    img = bytearray(open(SRC, 'rb').read())
    if len(img) != 0x1ffffc0:
        raise SystemExit('not a main block')
    o = CASE3 - B
    if bytes(img[o:o + 8]) != CASE3_ORIG:
        raise SystemExit('the value-3 case holds %s' % bytes(img[o:o + 8]).hex(' '))
    d = LIST_NEW - B
    if img[d:d + 64] != b'\xff' * 64:
        raise SystemExit('the data cave is not 0xFF')
    lst = struct.pack('<%dI' % len(ITEMS), *ITEMS)
    img[d:d + len(lst)] = lst
    img[o:o + 6] = bytes([0xFC, 0xDF]) + struct.pack('<I', LIST_NEW)   # mov LIST_NEW,a3
    img[o + 6] = 0x80                                                   # mov imm8,d0
    img[o + 7] = len(ITEMS)
    out = os.path.join(OMS, 'out-fs1', 'e14p-h0-main.bin')
    open(out, 'wb').write(bytes(img))
    diff = sum(1 for x, y in zip(open(SRC, 'rb').read(), img) if x != y)
    print('main block %s  sha256 %s  (%d bytes differ)' % (out, hashlib.sha256(img).hexdigest(), diff))
    print('rows for value 3: %s' % ITEMS)


if __name__ == '__main__':
    main(sys.argv[1:])
