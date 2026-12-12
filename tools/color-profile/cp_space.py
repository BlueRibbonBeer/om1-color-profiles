"""Space audit for the E146 picture-mode patch: where can the extended tables live?
Mirrors the E148 recipe's REGIONS (freed by sharing the three identical record
tables) plus any FF padding found around them.
Read-only."""
import struct
import sys

data = open('E1439999.blk0.bin', 'rb').read()
BASE = 0x60021020
out = sys.stdout.write
def at(a): return a - BASE

RECS = [0x605ecaa8, 0x605ef0e8, 0x605efae8]      # 3 x 2560 B identical
VALS = [0x605e7010, 0x605e7274, 0x605e7314]      # 3 x 160 B identical

# what follows each record table: is the region between tables free (FF) or used?
out('=== around the record tables ===\n')
for r in RECS:
    seg = data[at(r) + 2560: at(r) + 2560 + 64]
    out('after %s : %s...\n' % (hex(r), seg[:32].hex(' ')))
out('\n=== between record tables (0x605ecaa8+2560 .. 0x605ef0e8) ===\n')
gap1 = data[at(0x605ecaa8) + 2560: at(0x605ef0e8)]
out('len %d, all FF: %s, all zero: %s\n' % (len(gap1), set(gap1) == {0xff}, set(gap1) == {0}))
gap2 = data[at(0x605ef0e8) + 2560: at(0x605efae8)]
out('between 504 and 505: len %d, all FF: %s, all zero: %s\n' % (len(gap2), set(gap2) == {0xff}, set(gap2) == {0}))

# runs of 256+ FF bytes in the data area 0x605e0000..0x605f0000 and 0x61500000..0x61530000
def ff_runs(lo, hi, minimum=256):
    runs, i, n = [], at(lo), at(hi)
    while i < n:
        if data[i] == 0xff:
            j = i
            while j < n and data[j] == 0xff:
                j += 1
            if j - i >= minimum:
                runs.append((hex(i + BASE), j - i))
            i = j
        else:
            i += 1
    return runs
out('\n=== FF runs >= 256 B in 0x605e0000..0x60600000 ===\n')
for r in ff_runs(0x605e0000, 0x60600000):
    out('  %s len %d\n' % r)
out('\n=== FF runs >= 256 B in 0x61500000..0x61530000 ===\n')
for r in ff_runs(0x61500000, 0x61530000):
    out('  %s len %d\n' % r)
out('\n=== FF runs >= 256 B in 0x605a0000..0x605b0000 (rules area) ===\n')
for r in ff_runs(0x605a0000, 0x605b0000):
    out('  %s len %d\n' % r)
out('\n=== FF runs >= 256 B in 0x605c0000..0x605d0000 (rule table area) ===\n')
for r in ff_runs(0x605c0000, 0x605d0000):
    out('  %s len %d\n' % r)

# who references the 504 / 505 record tables and value arrays (must be only the descriptors)
out('\n=== references to the 504/505 tables ===\n')
for t in RECS[1:] + VALS[1:]:
    needle = struct.pack('<I', t)
    j, refs = 0, []
    while True:
        j = data.find(needle, j)
        if j < 0: break
        refs.append(hex(j + BASE)); j += 1
    out('  %s <- %s\n' % (hex(t), refs))
