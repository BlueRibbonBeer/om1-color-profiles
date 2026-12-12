#!/usr/bin/env python3
"""stage 2 probe H4 (simulator only): point the picture-mode page's default row list at Monochrome's list.

Change: the chooser's default case (0x611ae279, used by every picture-mode value >= 54) is pointed from
0x614ff95c {111, 866} (2 rows) at 0x614ff8cc {111, 7, 8, 130, 131, 105} (6 rows, all stock row types).

Purpose: on the Monochrome Profile tiles (57/58/59) read which setting id each row resolves to (0x60b7c5fa's d0)
and which settings a dial actually changes -- the data the set-remap hook needs.  Nothing else changes.

    python -I build_h4.py   -> out-fs1/e14p-h4-main.bin
"""
import hashlib
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OMS = os.path.dirname(HERE)
B = 0x60021020
SRC = os.path.join(OMS, 'out-fs1', 'e14p-cp3g-main.bin')
DEF = 0x611ae279                     # default case: mov 0x614ff95c,a3 ; mov 2,d0
DEF_ORIG = bytes.fromhex('fcdf5cf94f618002')
LIST = 0x614ff8cc                    # Monochrome's list
COUNT = 6


def main():
    img = bytearray(open(SRC, 'rb').read())
    o = DEF - B
    if bytes(img[o:o + 8]) != DEF_ORIG:
        raise SystemExit('the default case holds %s' % bytes(img[o:o + 8]).hex(' '))
    img[o:o + 6] = bytes([0xFC, 0xDF]) + struct.pack('<I', LIST)
    img[o + 7] = COUNT
    out = os.path.join(OMS, 'out-fs1', 'e14p-h4-main.bin')
    open(out, 'wb').write(bytes(img))
    print('main block %s  sha256 %s' % (out, hashlib.sha256(img).hexdigest()[:16]))


if __name__ == '__main__':
    main()
