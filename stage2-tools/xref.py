"""xref.py <main.bin> <addr>[,<addr>...] : where each 32-bit value is referenced in the code (immediate operands),
with the enclosing function (nearest call target at or below) and that function's size and caller count.
Addresses are run-time.  Optional: --callers <fn>[,<fn>...] lists call sites of functions."""
import bisect, struct, sys
import numpy as np
B = 0x60021020
REC = np.dtype([('addr', '<u4'), ('len', 'u1'), ('b0', 'u1'), ('b1', 'u1'), ('kind', 'u1'), ('pad', 'u1'), ('target', '<u4')])
t = np.fromfile('//wsl.localhost/Ubuntu/srv/s0/e146.tbl', dtype=REC)
a = t['addr']
c = np.flatnonzero(t['kind'] == 1)
entries = np.unique(t['target'][c])
def entry(x):
    k = bisect.bisect_right(entries, x) - 1
    return int(entries[k]) if k >= 0 else None
def esize(e):
    k = bisect.bisect_right(entries, e)
    return int(entries[k]) - e if k < len(entries) else -1
def ncall(e):
    return int((t['target'] == e).sum())
args = sys.argv[1:]
if len(args) > 1 and "," in args[1] and args[1] != "--callers":
    args = [args[0]] + args[1].split(",") + args[2:]
img = open(args[0], 'rb').read()
if args[1] == '--callers':
    for f in args[2:]:
        e = int(f, 16)
        sites = np.flatnonzero(t['target'] == e)
        print('0x%08x: %d call sites' % (e, len(sites)))
        for i in sites:
            s = int(t['addr'][i])
            en = entry(s)
            print('    at 0x%08x  in fn 0x%08x (size %d, %d callers)' % (s, en, esize(en), ncall(en)))
else:
    for f in args[1:]:
        v = int(f, 16)
        needle = struct.pack('<I', v)
        hits, st = [], img.find(needle)
        while st >= 0:
            hits.append(st + B); st = img.find(needle, st + 1)
        print('0x%08x referenced from:' % v)
        for h in hits:
            if 0x60021020 <= h < 0x61b00000:
                en = entry(h)
                print('    0x%08x  in fn 0x%08x (size %d, %d callers)' % (h, en, esize(en), ncall(en)))
