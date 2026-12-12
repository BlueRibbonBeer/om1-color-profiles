#!/usr/bin/env python3
"""stage 3, fix 3: drop the freezing engine raws for real-machine-proven ones, restore value delivery.

Real machine: selecting any profile tile freezes live view (frame freezes, recovers on a stock
mode) -- the CPU2 pipeline chokes on the raw 11/12 families despite Gemini's neutralizers.  Both
replacement raws are real-machine proven from our stage-1 line: 54/55/56 (cp3a: color profiles
visibly differ from Vivid) and 5 (build G: monochrome, B&W, per-set differences visible).

Changes on top of fix2, nothing else:
  1. records rows 40-42 (54-56): w0 11 -> 54/55/56;  rows 43-45 (57-59): w0 12 -> 5  (3 arrays)
  2. 0x603f694f: restore the stock `beq` Gemini NOPed (cb cb -> c8 0a) -- with safe raws we want
     the exactly-proven stock path back
  3. install build A's stage-1 hook (proven on the real machine): the 7-byte call at 0x603f6932
     into the free cave 0x6030f05b (877 B) -- it writes each profile's set values into the
     effective settings and restores leftovers on leaving

    python -I build_fix3.py
"""
import hashlib
import os
import struct

HERE = os.path.dirname(os.path.abspath(__file__))
OMS = os.path.dirname(HERE)
SRC = os.path.join(OMS, 'out-fs1', 'e14p-wheel-fix2-main.bin')
DST = os.path.join(OMS, 'out-fs1', 'e14p-wheel-fix3-main.bin')
HOOKBIN = os.path.join(OMS, 'stage1-tools', 'build', 'hook_a.hook.bin')
CODEBIN = os.path.join(OMS, 'stage1-tools', 'build', 'hook_a.code.bin')
BASE = 0x60021020
RECS = (0x6002a800, 0x6002b500, 0x6002c200)
HOOK_SITE, CAVE = 0x603f6932, 0x6030f05b


def main():
    data = bytearray(open(SRC, 'rb').read())
    if hashlib.sha256(bytes(data)).hexdigest() != 'e1b62b6db352d6f2131957bbcf14c04250f9d7cab7a8d704d31bf037240245de':
        raise SystemExit('not the fix2 main block')
    hook = open(HOOKBIN, 'rb').read()
    code = open(CODEBIN, 'rb').read()
    if len(hook) != 7 or hook[0] != 0xDD or hook[5:] != b'\xa0\x0c':
        raise SystemExit('bad hook binary: %s' % hook.hex(' '))
    rel = int.from_bytes(hook[1:5], 'little', signed=True)
    tgt = (HOOK_SITE + rel) & 0xFFFFFFFF
    if not (CAVE <= tgt < CAVE + len(code)):
        raise SystemExit('hook calls 0x%x, expected the cave 0x%x' % (tgt, CAVE))

    # 1. safe raws
    for ra in RECS:
        for row, val, newraw in ((40, 54, 54), (41, 55, 55), (42, 56, 56), (43, 57, 5), (44, 58, 5), (45, 59, 5)):
            at = ra - BASE + 64 * row
            vt = struct.unpack_from('<I', data, ra - 0x100 - BASE + 4 * row)[0]
            cur = struct.unpack_from('<4I', data, at)
            oldraw = 11 if row <= 42 else 12
            n = row - 39 if row <= 42 else row - 42      # the set number already in w2
            want = (newraw, 0, n, 0)
            if vt != val or cur[:4] != (oldraw, 0, n, 0):
                raise SystemExit('rec 0x%08x row %d: vt %s rec %s' % (ra, row, vt, cur[:4]))
            struct.pack_into('<4I', data, at, *want)
            print('rec 0x%08x row %d (value %d): w0 %d -> %d' % (ra, row, val, oldraw, newraw))

    # 2. restore the stock section end words Gemini lowered (his icons and this hook's cave
    #    sit above them = stale RAM on the camera; stock loaded this far every boot)
    for addr, cur, want in ((0x60045f05, 0x6030d000, 0x60349990), (0x60045f0d, 0x606f7000, 0x60708120)):
        o = addr - BASE
        got = struct.unpack_from('<I', data, o)[0]
        if got != cur:
            raise SystemExit('end word 0x%08x holds 0x%08x, expected 0x%08x' % (addr, got, cur))
        struct.pack_into('<I', data, o, want)
        print('end word 0x%08x: 0x%08x -> 0x%08x (stock)' % (addr, cur, want))

    # 2b. restore the stock beq
    o = 0x603f694f - BASE
    if data[o:o + 2] != b'\xcb\xcb':
        raise SystemExit('0x603f694f is %s, expected the NOP cb cb' % data[o:o + 2].hex(' '))
    data[o:o + 2] = b'\xc8\x0a'
    print('0x603f694f: cb cb -> c8 0a (stock beq restored)')

    # 3. stage-1 hook
    o = HOOK_SITE - BASE
    if data[o:o + 7] != bytes.fromhex('dd8b2bffffa00c'):
        raise SystemExit('hook site holds %s' % data[o:o + 7].hex(' '))
    data[o:o + 7] = hook
    c = CAVE - BASE
    if data[c:c + len(code)] != b'\xff' * len(code):
        raise SystemExit('cave not free')
    data[c:c + len(code)] = code
    print('hook: 7 B call at 0x603f6932 -> 0x%x, %d B code at cave 0x%08x' % (tgt, len(code), CAVE))

    out = bytes(data)
    open(DST, 'wb').write(out)
    print('wrote %s\n  sha256 %s' % (DST, hashlib.sha256(out).hexdigest()))


if __name__ == '__main__':
    main()
