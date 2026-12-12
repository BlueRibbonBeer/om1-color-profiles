#!/usr/bin/env python3
"""stage 3, fix 2: move the wheel's runtime state out of XIP flash into RAM.

Gemini's wheel keeps its state at 0x60122370..0x6012238f -- inside the flash image.  The
emulator maps the main block as writable RAM so it works there, but on the real camera that
range is execute-in-place flash: plain stores are dropped, so g_wheel_active can never become 1
and the wheel never draws (same class of failure as the W9 latch at 0x60310bf4).

Fix: point all 21 immediates at a RAM mirror with the same layout, 0xa32e9500..0xa32e951f
(the 0xa32e94a0..0xa32ed0c0 band the ioexp survey verified as unreferenced; read zero on the
running instance).  On top of fix1 (mono tile records).

    python -I build_fix2.py
"""
import hashlib
import os
import struct

HERE = os.path.dirname(os.path.abspath(__file__))
OMS = os.path.dirname(HERE)
SRC = os.path.join(OMS, 'out-fs1', 'e14p-wheel-fix1-main.bin')
DST = os.path.join(OMS, 'out-fs1', 'e14p-wheel-fix2-main.bin')
BASE = 0x60021020
RAM = 0xa32e9500
REGIONS = [(0x6002a6c0, 0x6002a700), (0x6002c300, 0x6002f300), (0x6002fa00, 0x60030000),
           (0x6030cff0, 0x603106e0), (0x60122100, 0x60122370), (0x60122390, 0x60122798)]
MOVES = {0x60122370: RAM, 0x60122374: RAM + 4, 0x60122378: RAM + 8, 0x60122384: RAM + 0x14}


def main():
    data = bytearray(open(SRC, 'rb').read())
    src_sha = hashlib.sha256(bytes(data)).hexdigest()
    if src_sha != '194b9f8edccfaf1fcb2ad25798c17b5194c9e361a1bb17609fd7d414d409f18f':
        raise SystemExit('not the fix1 main block: %s' % src_sha)
    total = 0
    for old, new in sorted(MOVES.items()):
        pat = struct.pack('<I', old)
        rep = struct.pack('<I', new)
        n = 0
        for lo, hi in REGIONS:
            i = data.find(pat, lo - BASE, hi - BASE)
            while i >= 0:
                data[i:i + 4] = rep
                n += 1
                print('0x%08x: 0x%08x -> 0x%08x' % (BASE + i, old, new))
                i = data.find(pat, i + 1, hi - BASE)
        total += n
    # no references to the old addresses may remain anywhere in his code
    left = 0
    for old in MOVES:
        pat = struct.pack('<I', old)
        for lo, hi in REGIONS:
            i = data.find(pat, lo - BASE, hi - BASE)
            while i >= 0:
                left += 1
                i = data.find(pat, i + 1, hi - BASE)
    assert left == 0, '%d old references remain' % left
    out = bytes(data)
    open(DST, 'wb').write(out)
    print('%d immediates moved; wrote %s' % (total, DST))
    print('  sha256 %s' % hashlib.sha256(out).hexdigest())


if __name__ == '__main__':
    main()
