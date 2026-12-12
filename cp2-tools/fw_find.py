"""Find a raw byte pattern in a decoded firmware block and print u16 words around each hit.

    python -I fw_find.py <block.bin> <base_hex> <hexbytes> [before=8] [after=16] [max_hits=12]
Exact hex bytes (no separators).  The hit is marked [..] and its runtime address printed;
after the word list, every place that stores the hit's address as a u32 (pointer reference) is listed.
"""
import struct
import sys

path, base = sys.argv[1], int(sys.argv[2], 16)
spec = sys.argv[3]
before = int(sys.argv[4]) if len(sys.argv) > 4 else 8
after = int(sys.argv[5]) if len(sys.argv) > 5 else 16
mx = int(sys.argv[6]) if len(sys.argv) > 6 else 12
img = open(path, 'rb').read()
pat = bytes.fromhex(spec)


def u16(o):
    return struct.unpack_from('<H', img, o)[0] if 0 <= o <= len(img) - 2 else None


j, n = 0, 0
while n < mx:
    j = img.find(pat, j)
    if j < 0:
        break
    n += 1
    lo = j - 2 * before
    words = [u16(q) for q in range(lo, j + len(pat) + 2 * after, 2)]
    cells = []
    for k, w in enumerate(words):
        mark = '[' if lo + 2 * k == j else ''
        end = ']' if lo + 2 * k == j + len(pat) - 2 else ''
        cells.append('%s%d%s' % (mark, w if w is not None else -1, end))
    print('hit @%x (file %x): %s' % (j + base, j, ' '.join(cells)))
    needle, k, refs = struct.pack('<I', j + base), 0, []
    while True:
        k = img.find(needle, k)
        if k < 0:
            break
        refs.append('%x[%s]' % (k + base, img[max(k - 2, 0):k].hex()))
        k += 1
    print('     refs: ' + (' '.join(refs[:16]) or '-') + (' (%d more)' % (len(refs) - 16) if len(refs) > 16 else ''))
    j += 1
print('%d hits' % n)
