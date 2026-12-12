#!/usr/bin/env python3
"""Find a function of one firmware build in another by its leading bytes (stage 0; read-only).

The three bodies share code, so a function's first bytes usually recur once in a sibling body; where they do not, the
match is reported and the function has to be found by its string references or its callers instead.

    python3 xmatch.py <ref image> <ref base> <target image> <target base> <ref address>[:<name>] ...
    bases: E143 in om-emu's disassembly notation 0x50000000, the others' runtime base 0x60021020.
For each address the longest prefix (64 .. 12 bytes) that recurs at most MAXH times in the target is reported.
"""
import sys

MAXH = 4


def main(argv):
    rimg, rbase, timg, tbase = open(argv[0], 'rb').read(), int(argv[1], 16), open(argv[2], 'rb').read(), int(argv[3], 16)
    for spec in argv[4:]:
        ra, _, name = spec.partition(':')
        ra, ro = int(ra, 16), int(ra, 16) - rbase
        if not 0 <= ro < len(rimg):
            print('%08x %-28s outside the reference image' % (ra, name))
            continue
        found = None
        for L in (64, 48, 40, 32, 24, 16, 12):
            pat, hits, o = rimg[ro:ro + L], [], timg.find(rimg[ro:ro + L])
            while o >= 0 and len(hits) <= MAXH:
                hits.append(o)
                o = timg.find(pat, o + 1)
            if 1 <= len(hits) <= MAXH:
                found = (L, hits)
                break
        if found:
            L, hits = found
            print('%08x %-28s %2d B -> %s' % (ra, name, L, ', '.join('%08x (d %+d)' % (tbase + h, (tbase + h) - ra) for h in hits)))
        else:
            print('%08x %-28s NO unique prefix (0 or >%d matches at every length)' % (ra, name, MAXH))


if __name__ == '__main__':
    main(sys.argv[1:])
