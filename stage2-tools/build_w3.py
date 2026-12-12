#!/usr/bin/env python3
"""stage 4, probe builds W3x (simulator only): H3 with an extra row of ONE test item in the Color Profiles' row list,
to see what the page does with an item it has never seen and which lookups fail.

    python -I build_w3.py <item | item,item,...> <tag>     -> out-fs1/e14p-<tag>-main.bin (+ /root/fw/e14p-<tag>-main.bin)
Row list {111, 7, 8} becomes {111, 7, <item>, 8} (or the given list); the new list sits after the Monochrome list in the segment-1 cave.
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
STUB_COLOUR = 0x6030f3f0
OLD_LIST, OLD_COUNT = 0x60310bd4, 3
NEW_LIST = 0x60310bf4


def main():
    items = [int(x) for x in sys.argv[1].split(',')]
    tag = sys.argv[2]
    if sys.argv[1].isdigit():
        items = [111, 7, items[0], 8]
    img = bytearray(open(SRC, 'rb').read())
    if hashlib.sha256(img).hexdigest() != SRC_SHA:
        raise SystemExit('not the H3 main block')

    def poke(addr, old, new):
        o = addr - B
        if bytes(img[o:o + len(old)]) != old:
            raise SystemExit('0x%08x holds %s, expected %s' % (addr, bytes(img[o:o + len(old)]).hex(' '), old.hex(' ')))
        img[o:o + len(new)] = new

    if bytes(img[NEW_LIST - B:NEW_LIST - B + 4 * len(items)]) != b'\xff' * (4 * len(items)):
        raise SystemExit('the place for the new list is not free')
    poke(STUB_COLOUR, b'\xfc\xdf' + struct.pack('<I', OLD_LIST), b'\xfc\xdf' + struct.pack('<I', NEW_LIST))
    poke(STUB_COLOUR + 6, bytes([0x80, OLD_COUNT]), bytes([0x80, len(items)]))
    img[NEW_LIST - B:NEW_LIST - B + 4 * len(items)] = struct.pack('<%dI' % len(items), *items)
    new = bytes(img)
    out = os.path.join(OMS, 'out-fs1', 'e14p-%s-main.bin' % tag)
    open(out, 'wb').write(new)
    print('main block %s  sha256 %s' % (out, hashlib.sha256(new).hexdigest()))
    subprocess.run(['wsl', '-u', 'root', '--', 'bash', '-c',
                    'cp /mnt/c/Users/Administrator/Desktop/OMS/out-fs1/e14p-%s-main.bin /root/fw/e14p-%s-main.bin' % (tag, tag)],
                   check=True)


if __name__ == '__main__':
    main()
