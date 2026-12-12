#!/usr/bin/env python3
"""stage 3, fix 5: engage the CP engine family (raw 11) with the native prop path un-neutered.

Plan C round 1.  E147's Color Profile runs engine raw 11 and its app-side prop sync sends
family prop 63153 + the indexed value array via prop 63210; E146's stock prop site
(0x603ddb70 area) natively does all of that when the raw slot holds 11/12 -- Gemini's
map_37689 hook rewrote the slot to 7/2 which left the props saying "CP family" while the
engine got an unrelated raw (possibly the very freeze).  This build:

  1. records rows 40-42 (UI 54-56): w0 9 -> 11   (three arrays; CP family raw, as E147)
  2. restore stock bytes at 0x603ddba8 (8 B) -- un-neutralize the prop sync path
Mono rows 43-45 keep raw 5.  hook_a, sync_presets, the h-hooks and the wheel UI stay.

    python -I build_fix5.py
"""
import hashlib
import os
import struct

HERE = os.path.dirname(os.path.abspath(__file__))
OMS = os.path.dirname(HERE)
SRC = os.path.join(OMS, 'out-fs1', 'e14p-wheel-fix4-main.bin')
DST = os.path.join(OMS, 'out-fs1', 'e14p-wheel-fix5-main.bin')
BASE = 0x60021020
RECS = (0x6002a800, 0x6002b500, 0x6002c200)
HOOK_SITE = 0x603ddba8
STOCK = bytes.fromhex('5c04fc505793') + b'\x00\x00'   # mov (4,sp),a0; movbu d0,(37719,a0)


def main():
    data = bytearray(open(SRC, 'rb').read())
    if hashlib.sha256(bytes(data)).hexdigest() != '4325bc58b588eb83aa4b8453bb6bdf4cff5e8ea220686d6abb0a42e65b4528bb':
        raise SystemExit('not the fix4 main block')
    for ra in RECS:
        for row, val in ((40, 54), (41, 55), (42, 56)):
            at = ra - BASE + 64 * row
            vt = struct.unpack_from('<I', data, ra - 0x100 - BASE + 4 * row)[0]
            cur = struct.unpack_from('<4I', data, at)
            n = row - 39
            if vt != val or cur[:4] != (9, 0, n, 0):
                raise SystemExit('rec 0x%08x row %d: vt %s rec %s' % (ra, row, vt, cur[:4]))
            struct.pack_into('<4I', data, at, 11, 0, n, 0)
            print('rec 0x%08x row %d (value %d): w0 9 -> 11' % (ra, row, val))
    o = HOOK_SITE - BASE
    if data[o:o + 5] != bytes.fromhex('dc2414c5ff') or data[o + 5:o + 8] != b'\xcb\xcb\xcb':
        raise SystemExit('hook site 0x603ddba8 holds %s' % data[o:o + 8].hex(' '))
    data[o:o + 8] = STOCK
    print('0x603ddba8: neutralizer -> stock (mov (4,sp),a0; movbu d0,(37719,a0))')
    out = bytes(data)
    open(DST, 'wb').write(out)
    print('wrote %s\n  sha256 %s' % (DST, hashlib.sha256(out).hexdigest()))


if __name__ == '__main__':
    main()
