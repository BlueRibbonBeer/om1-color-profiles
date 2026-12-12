#!/usr/bin/env python3
"""stage 3, fix 10 (TEST BUILD): does the engine tint from every zone or one hue?

CP1's arming writes a fixed multi-zone pattern (7,0,7,0,...) into the live zones; CP2/CP3
keep their storage.  One look at CP1's preview answers it: multi-hue tint = the engine
consumes all twelve zones (multi-zone profiles are renderable); one-color tint = the CC
engine is a single-hue model (multi-zone needs engine work).  Leaving CP1 saves the
pattern over its storage (test build; CP2/CP3 untouched).

= the fix9 main block with the cave blob replaced (hook_a2 + test pattern, 1161 B).
The .hook2 jump and all fix7/8/9 patches are inside the blob / unchanged sites.

    python -I build_fix10.py
"""
import hashlib
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OMS = os.path.dirname(HERE)
SRC = os.path.join(OMS, 'out-fs1', 'e14p-wheel-fix9-main.bin')
DST = os.path.join(OMS, 'out-fs1', 'e14p-wheel-fix10-main.bin')
CODE = os.path.join(OMS, 'stage1-tools', 'build', 'hook_a2.code.bin')
BASE = 0x60021020
CAVE = 0x6030f05b
OLD_BLOB = 1093          # the fix9 cave blob


def main():
    data = bytearray(open(SRC, 'rb').read())
    if hashlib.sha256(bytes(data)).hexdigest() != 'af46f6702fdb82194ac24f116d6278c8a77c98eff5bfc1f2f1e13dc8b8e2b941':
        raise SystemExit('not the fix9 main block')
    code = open(CODE, 'rb').read()
    if len(code) > 1349:
        raise SystemExit('code too big for the cave')
    c = CAVE - BASE
    if bytes(data[c + len(code):c + 1349]) != b'\xff' * (1349 - len(code)):
        raise SystemExit('cave tail not free')
    data[c:c + len(code)] = code
    print('cave 0x%08x: %d -> %d B (CP1 multi-zone test pattern armed)' % (CAVE, OLD_BLOB, len(code)))
    out = bytes(data)
    open(DST, 'wb').write(out)
    print('wrote %s\n  sha256 %s' % (DST, hashlib.sha256(out).hexdigest()))


if __name__ == '__main__':
    main()
