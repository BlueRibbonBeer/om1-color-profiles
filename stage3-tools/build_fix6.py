#!/usr/bin/env python3
"""stage 3, fix 6: the CP presets ride the real Color Creator (plan D after fix5 froze).

fix5 proved raw 11 freezes without E147's app-side init.  The only zone path proven to
render on this body is the stock Color Creator itself, so the Color Profile tiles become
preset switchers: selecting CP1/2/3 applies that set's values and then the mode becomes
the REAL Color Creator (111 := 21) -- engine raw 9, stock pipeline, zones render.
While the flag is up the stock leave-restore keeps its hands off the zones; leaving to a
normal mode copies the live zones back into the preset's storage (wheel edits persist)
and clears the flag.  Monochrome keeps its own modes (raw 5).

  1. records rows 40-42 (UI 54-56): w0 11 -> 9   (three arrays; the CC engine raw)
  2. cave 0x6030f05b: hook_a's code -> hook_a2 (preset switch + persist; 1037 B)
The hook site 0x603f6932 keeps its call (same cave target).  hook_a2 keeps the preset
bookkeeping at the top (every way out of a preset saves the zones first), holds the
preset flag/pid in the cave (boot-loaded, so both start at 0) and invalidates the
profile-index slot in nh_reset (a stale index would bounce a leave straight back into
the Color Creator).

    python -I build_fix6.py
"""
import hashlib
import os
import struct

HERE = os.path.dirname(os.path.abspath(__file__))
OMS = os.path.dirname(HERE)
SRC = os.path.join(OMS, 'out-fs1', 'e14p-wheel-fix5-main.bin')
DST = os.path.join(OMS, 'out-fs1', 'e14p-wheel-fix6-main.bin')
CODE = os.path.join(OMS, 'stage1-tools', 'build', 'hook_a2.code.bin')
BASE = 0x60021020
RECS = (0x6002a800, 0x6002b500, 0x6002c200)
CAVE = 0x6030f05b


def main():
    data = bytearray(open(SRC, 'rb').read())
    if hashlib.sha256(bytes(data)).hexdigest() != 'e99bbb275e639809d803bd1f8a38a937c5323d5b0c89f5fb0765d347c0bdb89b':
        raise SystemExit('not the fix5 main block')
    code = open(CODE, 'rb').read()
    old = open(os.path.join(OMS, 'stage1-tools', 'build', 'hook_a.code.bin'), 'rb').read()
    if len(code) > 1349:
        raise SystemExit('code too big for the cave')

    for ra in RECS:
        for row, val in ((40, 54), (41, 55), (42, 56)):
            at = ra - BASE + 64 * row
            vt = struct.unpack_from('<I', data, ra - 0x100 - BASE + 4 * row)[0]
            cur = struct.unpack_from('<4I', data, at)
            n = row - 39
            if vt != val or cur[:4] != (11, 0, n, 0):
                raise SystemExit('rec 0x%08x row %d: vt %s rec %s' % (ra, row, vt, cur[:4]))
            struct.pack_into('<4I', data, at, 9, 0, n, 0)
            print('rec 0x%08x row %d (value %d): w0 11 -> 9' % (ra, row, val))

    c = CAVE - BASE
    if bytes(data[c:c + len(old)]) != old:
        raise SystemExit('cave does not hold hook_a code')
    if bytes(data[c + len(old):c + len(code)]) != b'\xff' * (len(code) - len(old)):
        raise SystemExit('cave tail not free')
    data[c:c + len(code)] = code
    print('cave 0x%08x: hook_a (%d B) -> hook_a2 (%d B)' % (CAVE, len(old), len(code)))

    site = 0x603f6932 - BASE
    if data[site:site + 7] != bytes.fromhex('dd8b2bffffa00c') and data[site] != 0xDD:
        raise SystemExit('hook site changed: %s' % data[site:site + 7].hex(' '))
    out = bytes(data)
    open(DST, 'wb').write(out)
    print('wrote %s\n  sha256 %s' % (DST, hashlib.sha256(out).hexdigest()))


if __name__ == '__main__':
    main()
