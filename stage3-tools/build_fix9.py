#!/usr/bin/env python3
"""stage 3, fix 9: the panel refresh must not clobber the wheel's live edits.

Real machine after fix8: the wheel edits the live zones (base 909) but a turn does nothing
at all.  The panel's refresh method (0x6002d97e: paints the 13 views, command 0x900C) ends
with `calls 0x6002d828; calls 0x6002d845` -- every refresh re-applies set -> live silently,
so each wheel write is snapped back before it can show.  (With the old set-storage base the
same re-apply was harmless -- that is why fix7's wheel turned.)

Fix: NOP the refresh tail's apply call; the one-shot apply at panel construction
(0x6002d965) stays, so opening the panel still shows the set's values.

  0x6002d9e4  calls 0x6002d845 (fa ff 61 fe) -> cb cb cb cb (4x nop)

    python -I build_fix9.py
"""
import hashlib
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OMS = os.path.dirname(HERE)
SRC = os.path.join(OMS, 'out-fs1', 'e14p-wheel-fix8-main.bin')
DST = os.path.join(OMS, 'out-fs1', 'e14p-wheel-fix9-main.bin')
BASE = 0x60021020
ADDR, OLD, NEW = 0x6002d9e4, bytes.fromhex('faff61fe'), bytes.fromhex('cbcbcbcb')


def main():
    data = bytearray(open(SRC, 'rb').read())
    if hashlib.sha256(bytes(data)).hexdigest() != 'd9d47f5a853d33ef831d1d3f639e8874040735c78c6bbb980d467dc80936a6e9':
        raise SystemExit('not the fix8 main block')
    o = ADDR - BASE
    if bytes(data[o:o + 4]) != OLD:
        raise SystemExit('0x%08x: expected %s, found %s' % (ADDR, OLD.hex(' '), bytes(data[o:o + 4]).hex(' ')))
    data[o:o + 4] = NEW
    print('0x%08x: %s -> %s (refresh tail apply NOPed)' % (ADDR, OLD.hex(' '), NEW.hex(' ')))
    out = bytes(data)
    open(DST, 'wb').write(out)
    print('wrote %s\n  sha256 %s' % (DST, hashlib.sha256(out).hexdigest()))


if __name__ == '__main__':
    main()
