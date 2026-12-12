#!/usr/bin/env python3
"""stage 3, fix 7: the wheel UI takes over the preset's Color Creator.

The real machine proved fix6 renders (the preset tint shows, the dial follows) -- the stock
CC editor is the only limit: it edits one zone and clears the rest, so only one color's
saturation survives.  Gemini's 12-sector wheel edits them all, but its gates read the mode
through 0x6002d828 and fire only for tiles 54..56, which no longer rest at their own mode.

One point fixes all twelve gates (every caller compares 54..56 right after the call, and
the wheel's set-storage base and zone mirror feed off the same value): the helper's entry
becomes a jump to mode_map in the cave -- plain modes pass through; mode 21 with the preset
flag up reads as the arming tile (53 + pid), so the wheel panel, its set base
(921 + 12*(tile-54)) and the 921.. -> 909.. mirror all work unchanged in the preset.

  1. cave 0x6030f05b: hook_a2 blob 1037 -> 1089 B (mode_map appended; hook_a2 itself is unchanged)
  2. 0x6002d828: the helper's first 5 bytes -> jmp mode_map (its 23-byte corpse stays)

    python -I build_fix7.py
"""
import hashlib
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OMS = os.path.dirname(HERE)
SRC = os.path.join(OMS, 'out-fs1', 'e14p-wheel-fix6-main.bin')
DST = os.path.join(OMS, 'out-fs1', 'e14p-wheel-fix7-main.bin')
CODE = os.path.join(OMS, 'stage1-tools', 'build', 'hook_a2.code.bin')
HOOK2 = os.path.join(OMS, 'stage1-tools', 'build', 'hook_a2.hook2.bin')
BASE = 0x60021020
CAVE = 0x6030f05b
HELPER = 0x6002d828
OLD_BLOB = 1037          # the fix6 cave blob
HELPER_OLD = bytes.fromhex('f8fef8dd34')   # add -8,sp ; call 0x60b7b75f (the old body's head)


def main():
    data = bytearray(open(SRC, 'rb').read())
    if hashlib.sha256(bytes(data)).hexdigest() != '3af80bbc6f3dcd7fc3dede968d44a624203aa76635385bfdd65a819ba7197815':
        raise SystemExit('not the fix6 main block')
    code = open(CODE, 'rb').read()
    hook2 = open(HOOK2, 'rb').read()

    c = CAVE - BASE
    if len(code) > 1349:
        raise SystemExit('code too big for the cave')
    if bytes(data[c + len(code):c + 1349]) != b'\xff' * (1349 - len(code)):
        raise SystemExit('cave tail not free')
    data[c:c + len(code)] = code
    print('cave 0x%08x: hook_a2 %d -> %d B (mode_map appended)' % (CAVE, OLD_BLOB, len(code)))

    h = HELPER - BASE
    if bytes(data[h:h + 5]) != HELPER_OLD:
        raise SystemExit('helper entry changed: %s' % bytes(data[h:h + 5]).hex(' '))
    if len(hook2) != 5:
        raise SystemExit('hook2 is not the 5-byte jump: %d B' % len(hook2))
    data[h:h + 5] = hook2
    print('0x%08x: mode helper entry -> jmp mode_map' % HELPER)

    site = 0x603f6932 - BASE
    if data[site:site + 7] != bytes.fromhex('dd8b2bffffa00c') and data[site] != 0xDD:
        raise SystemExit('hook site changed: %s' % data[site:site + 7].hex(' '))
    out = bytes(data)
    open(DST, 'wb').write(out)
    print('wrote %s\n  sha256 %s' % (DST, hashlib.sha256(out).hexdigest()))


if __name__ == '__main__':
    main()
