"""Decode a settings group of the "descriptor DB": the picture-mode group and its record array.

    python -I fw_grp.py <block.bin> <base_hex> <group_addr_hex> [list_addr_hex list_count]
The group record is 17 u16 words: {id, setting ids..., 3200 terminator}, one of 34-byte records in an array.
The script finds the 20-byte descriptor (u16 id, u16 key, u32 array, u32 records, u16 a, u16 b) that names the
array and prints the record rows (first 4 u32 of each) next to an optional picture-mode value list.
"""
import struct
import sys

path, base = sys.argv[1], int(sys.argv[2], 16)
gaddr = int(sys.argv[3], 16)
img = open(path, 'rb').read()
N = len(img) & ~3


def off(a):
    return a - base


def u16(a):
    return struct.unpack_from('<H', img, off(a))[0]


gid = u16(gaddr)
words = struct.unpack_from('<17H', img, off(gaddr))
end = words.index(3200) if 3200 in words else 17
print('group @%x: id=%d settings=%s' % (gaddr, gid, list(words[:end])))

# every u32 stored in the image that can be the base of a 34-byte-record array holding the group record
cands = {}
for start in (0, 2):
    for k, (p,) in enumerate(struct.iter_unpack('<I', memoryview(img)[start:start + ((N - start) & ~3)])):
        d = gaddr - p
        if base <= p < gaddr and d % 34 == 0 and d < 34 * 600 and (k * 4 + start) % 2 == 0:
            if u16(p) < 4000:
                cands[p] = d // 34
print('array-base candidates: ' + (', '.join('%x(index %d)' % (p, i) for p, i in sorted(cands.items())) or '-'))

# every 20-byte descriptor in the image whose id is the group id and whose two pointers and sizes are plausible
for o in range(0, len(img) - 20, 2):
    if struct.unpack_from('<H', img, o)[0] != gid:
        continue
    rid, key, rec, val, a, b = struct.unpack_from('<HHIIHH', img, o)
    if not (base <= rec < base + len(img) and base <= val < base + len(img)):
        continue
    print('descriptor @%x: id=%d key=%d records=%x values=%x a=%d b=%d' % (o + base, rid, key, rec, val, a, b))
    size, count = (a, b) if a in (8, 12, 16, 20, 24, 32, 64, 68) else ((b, a) if b in (8, 12, 16, 20, 24, 32, 64, 68) else (0, 0))
    if not size:
        print('  (unrecognised row layout)')
        continue
    vals = struct.unpack_from('<%dI' % count, img, off(int(sys.argv[4], 16))) if len(sys.argv) > 5 and int(sys.argv[5]) == count else None
    print('  %d rows x %d B at %x' % (count, size, rec))
    for i in range(count):
        w = struct.unpack_from('<%dI' % (size // 4), img, off(rec + i * size))
        tail = [x for x in w[4:] if x]
        print('  [%2d] %-4s %s%s' % (i, vals[i] if vals else '', ' '.join(str(x) for x in w[:4]), ('  + %s' % tail) if tail else ''))
