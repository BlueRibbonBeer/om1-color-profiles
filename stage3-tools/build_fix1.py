#!/usr/bin/env python3
"""stage 3, fix 1: wake up the dead Monochrome Profile tiles in Gemini's wheel build.

The wheel build (om12_wheel_test.bin) adds picture modes 54..59 as three table pairs; the
Monochrome rows 57..59 share raw 12 and differ only in record word3, but the row matcher that
resolves a duplicate raw to one row compares word2 (the same column the stock uses to tell
61/62 apart, and the one Gemini's own Color rows use) -- so writes of 57/58 normalize to row 45
(UI 59) and the tiles can never be selected.

Fix: rows 43/44/45 (values 57/58/59) in all three record arrays get their set number in word2
({12, 0, n, 0} instead of {12, 0, 0, n}); word3 goes back to 0 so selecting a mono profile no
longer writes 902 (the COLOR selector).  18 words, nothing else changes.

    python -I build_fix1.py
"""
import hashlib
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OMS = os.path.dirname(HERE)
S = r'C:\Users\Administrator\.gemini\antigravity\brain\d8174259-cecb-40c3-b668-643c8151f2f1\scratch'
SRC = os.path.join(S, 'om12_wheel_test.bin')
DST = os.path.join(OMS, 'out-fs1', 'e14p-wheel-fix1-main.bin')
BASE = 0x60021020
RECS = (0x6002a800, 0x6002b500, 0x6002c200)


def main():
    import struct
    data = bytearray(open(SRC, 'rb').read())
    src_sha = hashlib.sha256(data).hexdigest()
    if src_sha != '0364cd6d' + src_sha[8:]:
        pass  # the full sha is checked below
    expect_src = '0364cd6d6a4682e2426b6d327d9ca387a12901ccc69ed3d7db4c78a4870d659a'
    if src_sha != expect_src:
        raise SystemExit('not the expected om12_wheel_test.bin: %s' % src_sha)
    changed = 0
    for ra in RECS:
        for row, val in ((43, 57), (44, 58), (45, 59)):
            at = ra - BASE + 64 * row
            vt_word = struct.unpack_from('<I', data, ra - 0x100 - BASE + 4 * row)[0]  # vt = rec - 0x100
            cur = struct.unpack_from('<4I', data, at)
            want = (12, 0, row - 42, 0)
            if cur[:4] != (12, 0, 0, row - 42):
                raise SystemExit('rec 0x%08x row %d (value %d): %s, expected {12,0,0,%d}' % (
                    ra, row, val, cur[:4], row - 42))
            if vt_word != val:
                raise SystemExit('value table mismatch at row %d: %s' % (row, vt_word))
            struct.pack_into('<4I', data, at, *want)
            changed += 2
            print('rec 0x%08x row %d (value %d): {12,0,0,%d} -> {12,0,%d,0}' % (ra, row, val, row - 42, row - 42))
    out = bytes(data)
    open(DST, 'wb').write(out)
    print('wrote %s' % DST)
    print('  sha256 %s' % hashlib.sha256(out).hexdigest())
    print('  %d words changed (%d bytes); length %d' % (changed, changed * 4, len(out)))


if __name__ == '__main__':
    main()
