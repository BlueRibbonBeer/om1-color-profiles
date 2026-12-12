#!/usr/bin/env python3
"""stage 4, probe build W1 (simulator only): put the classic Color Creator's wheel row (item 5028) into the Color
Profile pages' row list, to see whether the picture-mode page draws the wheel for the profiles.

H3 + one data change: the Color Profiles' row list {111, 7, 8} becomes {111, 5028, 7, 8}.  The new list goes after
the Monochrome list in the segment-1 cave, and stub_colour's two immediates (the list address, the row count) follow.
No redirection yet: on that row the sub dial changes setting 615 and the main dial 616, exactly as in the stock
Color Creator mode.

    python -I build_w1.py            -> out-fs1/e14p-w1-main.bin (+ /root/fw/e14p-w1-main.bin)
"""
import hashlib
import os
import struct
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OMS = os.path.dirname(HERE)
B = 0x60021020
SRC = os.path.join(OMS, 'out-fs1', 'e14p-h3-main.bin')
SRC_SHA = '2f47ec7ee9af805aad6ef9dcc5f78d4c1a2ab73452aef1d2e20f7bd6be7e9705'
STUB_COLOUR = 0x6030f3f0            # mov list,a3 (6 B) ; mov 3,d0 (2 B) ; jmp cont (5 B)
OLD_LIST, OLD_COUNT = 0x60310bd4, 3
NEW_LIST = 0x60310bf4               # right after the Monochrome list (0x60310be0 + 20 bytes); the cave runs to 0x60311560
ITEMS = (111, 5028, 7, 8)


def main():
    img = bytearray(open(SRC, 'rb').read())
    if hashlib.sha256(img).hexdigest() != SRC_SHA:
        raise SystemExit('not the H3 main block')

    def poke(addr, old, new):
        o = addr - B
        if bytes(img[o:o + len(old)]) != old:
            raise SystemExit('0x%08x holds %s, expected %s' % (addr, bytes(img[o:o + len(old)]).hex(' '), old.hex(' ')))
        img[o:o + len(new)] = new

    if bytes(img[NEW_LIST - B:NEW_LIST - B + 16]) != b'\xff' * 16:
        raise SystemExit('the place for the new list is not free')
    poke(STUB_COLOUR, b'\xfc\xdf' + struct.pack('<I', OLD_LIST), b'\xfc\xdf' + struct.pack('<I', NEW_LIST))
    poke(STUB_COLOUR + 6, bytes([0x80, OLD_COUNT]), bytes([0x80, len(ITEMS)]))
    img[NEW_LIST - B:NEW_LIST - B + 4 * len(ITEMS)] = struct.pack('<%dI' % len(ITEMS), *ITEMS)
    new = bytes(img)
    out = os.path.join(OMS, 'out-fs1', 'e14p-w1-main.bin')
    open(out, 'wb').write(new)
    print('main block %s  sha256 %s' % (out, hashlib.sha256(new).hexdigest()))
    subprocess.run(['wsl', '-u', 'root', '--', 'bash', '-c',
                    'cp /mnt/c/Users/Administrator/Desktop/OMS/out-fs1/e14p-w1-main.bin /root/fw/e14p-w1-main.bin'], check=True)


if __name__ == '__main__':
    main()
