"""List the byte ranges that differ between two main blocks, with the stock bytes and the new bytes.

    python diff_ranges.py <base_main.bin> <other_main.bin> [maxbytes]
"""
import sys

a = open(sys.argv[1], 'rb').read()
b = open(sys.argv[2], 'rb').read()
assert len(a) == len(b), (len(a), len(b))
BASE = 0x60021020
mx = int(sys.argv[3]) if len(sys.argv) > 3 else 48
out = sys.stdout.write
runs = []
i, n = 0, len(a)
while i < n:
    if a[i] != b[i]:
        j = i
        while j < n and a[j] != b[j]:
            j += 1
        runs.append((i, j))
        i = j
    else:
        i += 1
total = sum(j - i for i, j in runs)
out('%d differing bytes in %d runs\n' % (total, len(runs)))
for i, j in runs:
    out('%s..%s (%d B)\n    old %s\n    new %s%s\n' % (hex(i + BASE), hex(j + BASE), j - i, a[i:i + mx].hex(), b[i:i + mx].hex(), ' ...' if j - i > mx else ''))
