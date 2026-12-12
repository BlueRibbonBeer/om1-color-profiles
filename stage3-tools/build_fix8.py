#!/usr/bin/env python3
"""stage 3, fix 8: the wheel edits the live zones (what renders), not the set storage.

Real machine after fix7: the wheel shows in the preset and its edits persist, but the
preview never follows -- not even one zone -- while the stock CC editor's turns did (fix6).
The difference is the edit target: the stock editor's widgets edit the LIVE zones 909-920
(the array views write through the editor framework, which the engine watches), while
Gemini's wheel ctor hands the same machinery the preset's SET storage base
(921 + 12*(tile-54)), whose writes only reach the zones through the quiet mirror
(writer d1=2) the engine never re-reads.  The arming tint still showed because a mode
switch follows the arming write -- the engine re-reads everything then.

Fix: the ctor's base computation becomes a flat 909 (the live zones), two instruction
patches, six bytes:
  0x6002d921  mov 12,d1   (85 0c) -> mov 0,d1   (85 00)    the stride dies
  0x6002d925  add 921,d0  (fa c0 99 03) -> add 909,d0 (fa c0 8d 03)
Persistence is already covered: hook_a2 copies the live zones back into the armed
preset's storage on the way out, and re-arming applies storage -> live.  The mirror
helper 0x6002d845 (which must keep reading the set storage) is untouched.

    python -I build_fix8.py
"""
import hashlib
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OMS = os.path.dirname(HERE)
SRC = os.path.join(OMS, 'out-fs1', 'e14p-wheel-fix7-main.bin')
DST = os.path.join(OMS, 'out-fs1', 'e14p-wheel-fix8-main.bin')
BASE = 0x60021020
PATCHES = (
    (0x6002d921, bytes.fromhex('850c'), bytes.fromhex('8500')),            # mov 12,d1 -> mov 0,d1
    (0x6002d925, bytes.fromhex('fac09903'), bytes.fromhex('fac08d03')),    # add 921,d0 -> add 909,d0
)


def main():
    data = bytearray(open(SRC, 'rb').read())
    if hashlib.sha256(bytes(data)).hexdigest() != '2f531b406583a35dd57a85db282bbfd8c3d75c91b779cf52c090af26cfa90ade':
        raise SystemExit('not the fix7 main block')
    for addr, old, new in PATCHES:
        o = addr - BASE
        if bytes(data[o:o + len(old)]) != old:
            raise SystemExit('0x%08x: expected %s, found %s' % (addr, old.hex(' '), bytes(data[o:o + len(old)]).hex(' ')))
        data[o:o + len(new)] = new
        print('0x%08x: %s -> %s' % (addr, old.hex(' '), new.hex(' ')))
    out = bytes(data)
    open(DST, 'wb').write(out)
    print('wrote %s\n  sha256 %s' % (DST, hashlib.sha256(out).hexdigest()))


if __name__ == '__main__':
    main()
