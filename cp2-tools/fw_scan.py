"""Find arrays of little-endian u32 in a firmware block that contain a given u32 sequence and print each array
with its runtime address and the references to that address.

    python -I fw_scan.py <block.bin> <load_address_hex> <v0,v1,...> [max_values] [min_run]
An array = run of consecutive u32 (offset % 4 == 0) that are all < 0x10000.  Prints at most `max_values`
(default 80) values of each hit, and every place the hit's address is stored as a u32 (pointer reference)
with the two bytes preceding the reference (usually the opcode of a "mov imm32" load).
"""
import struct
import sys

path, base = sys.argv[1], int(sys.argv[2], 16)
vals = [int(v) for v in sys.argv[3].split(',')]
mx = int(sys.argv[4]) if len(sys.argv) > 4 else 80
min_run = int(sys.argv[5]) if len(sys.argv) > 5 else len(vals)
img = open(path, 'rb').read()
pat = struct.pack('<%dI' % len(vals), *vals)


def word(off):
    return struct.unpack_from('<I', img, off)[0] if 0 <= off <= len(img) - 4 else 0xffffffff


j = 0
hits = 0
while True:
    j = img.find(pat, j)
    if j < 0:
        break
    j += 1
    hits += 1
    start = j - 1
    while start % 4 == 0 and start - 4 >= 0 and word(start - 4) < 0x10000:
        start -= 4
    end = start
    while end + 4 <= len(img) and word(end) < 0x10000:
        end += 4
    n = (end - start) // 4
    if n < min_run:
        continue
    hit = j - 1
    lo = max(start, hit - 8 * 4)                     # print around the hit, not the whole run
    hi = min(end, hit + mx * 4)
    arr = struct.unpack_from('<%dI' % ((hi - lo) // 4), img, lo)
    print('array @%#x..%#x (file %#x), hit @%#x (+%d words):' % (start + base, end + base, start, hit + base, (hit - start) // 4))
    print('   ' + ' '.join(('[%d]' % v if lo + 4 * i == hit else str(v)) for i, v in enumerate(arr)) + (' ...' if end > hi else ''))
    needle, k, refs = struct.pack('<I', start + base), 0, []
    while True:
        k = img.find(needle, k)
        if k < 0:
            break
        refs.append('%s[%s]' % (hex(k + base), img[max(k - 2, 0):k].hex()))
        k += 1
    print('   refs: ' + (' '.join(refs[:12]) or '-') + (' (%d more)' % (len(refs) - 12) if len(refs) > 12 else ''))
print('%d hits' % hits)
