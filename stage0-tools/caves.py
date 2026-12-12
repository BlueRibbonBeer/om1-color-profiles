#!/usr/bin/env python3
"""Free-looking space INSIDE what the camera's boot loads (stage 0; read-only).

The boot copies each section only up to its end word (stage0-out/bootloads.txt); runs of fill bytes past a section's
end are not loaded.  This lists the runs of 0xFF (and, with --pad, of alignment padding 0x00/0xCB/0xFF runs) that lie
entirely inside a section's loaded range, largest first.

    python -I caves.py <main block> <min bytes> [--section N] [--all]
"""
import re
import sys

BASE = 0x60021020
RANGES = {      # E146 v1.3 (om-emu bootLoads, 2026-11-26): the reset head's copies and the ten sections, run-time
    'head': [(0x60030000, 0x60122800), (0x6034d000, 0x6037cde0), (0x60391800, 0x60398bd4), (0x6039a000, 0x603ad6d4), (0x61aa3000, 0x61aa4000)],
    'sections': [(1, 0x6012a000, 0x60349990), (2, 0x603b0800, 0x60708120), (3, 0x60750800, 0x60814000), (4, 0x6081e000, 0x60a88000), (5, 0x60ace000, 0x60ad1800),
                 (6, 0x60ad2000, 0x60f3d000), (7, 0x61035000, 0x61606800), (8, 0x61694800, 0x617da800), (9, 0x617ff000, 0x619a2000), (10, 0x619f3000, 0x61a9a800)]}


def where(a):
    for n, lo, hi in RANGES['sections']:
        if lo <= a < hi:
            return 'section %d' % n, lo, hi
    for lo, hi in RANGES['head']:
        if lo <= a < hi:
            return 'head copy', lo, hi
    return None, 0, 0


def runs(b, byte, minimum):
    out, i, n = [], 0, len(b)
    while i < n:
        if b[i] == byte:
            j = i
            while j < n and b[j] == byte:
                j += 1
            if j - i >= minimum:
                out.append((BASE + i, j - i))
            i = j
        else:
            i += 1
    return out


def main(argv):
    b = open(argv[0], 'rb').read()
    minimum = int(argv[1])
    want = int(argv[argv.index('--section') + 1]) if '--section' in argv else None
    rows = []
    for a, ln in runs(b, 0xFF, minimum):
        sec, lo, hi = where(a)
        if sec and a + ln <= hi and (want is None or sec == 'section %d' % want):
            rows.append((ln, a, sec, hi - (a + ln)))
    rows.sort(reverse=True)
    print('0xFF runs >= %d bytes entirely inside a loaded range: %d' % (minimum, len(rows)))
    for ln, a, sec, tail in rows[:40]:
        print("  0x%08x  %6d B  %-10s  (%d B before the loaded end)" % (a, ln, sec, tail))


if __name__ == '__main__':
    main(sys.argv[1:])
