"""Two small static helpers for a decoded firmware block (read-only).

    python -I fw_words.py <block.bin> <base_hex> <from> <to> [cols]     dump u32 words with runtime addresses
    python -I fw_words.py <block.bin> <base_hex> ptr <addr>[,<addr>...]  list pointer references (u32 equal to addr)
                                                                        with the 2 bytes before each reference
Words that are a printable C string start are flagged with "str" and the first 40 characters.
Addresses are runtime (base + file offset); base = the block's RAM view base, e.g. 0x60021020.
"""
import struct
import sys

path, base = sys.argv[1], int(sys.argv[2], 16)
img = open(path, 'rb').read()


def off(a):
    return a - base


def cstr(o, n=40):
    e = o
    while e < len(img) and e - o < n and 32 <= img[e] < 127:
        e += 1
    return e < len(img) and img[e] == 0 and e - o >= 3 and img[o:e].decode('latin1') or None


def w(o):
    return struct.unpack_from('<I', img, o)[0] if 0 <= o <= len(img) - 4 else None


def ptrs(a):
    needle, k, out = struct.pack('<I', a), 0, []
    while True:
        k = img.find(needle, k)
        if k < 0:
            break
        out.append('%x[%s]' % (k + base, img[max(k - 2, 0):k].hex()))
        k += 1
    return out


if sys.argv[3] == 'ptr':
    for a in (int(v, 16) for v in sys.argv[4].split(',')):
        p = ptrs(a)
        print('%x: %d refs: %s' % (a, len(p), ' '.join(p[:40])))
else:
    a, z = int(sys.argv[3], 16), int(sys.argv[4], 16)
    cols = int(sys.argv[5]) if len(sys.argv) > 5 else 8
    for p in range(a - (a - base) % 4, z, 4 * cols):
        cells = []
        for q in range(p, min(p + 4 * cols, z), 4):
            v = w(off(q))
            s = cstr(off(q)) if v is not None and base <= v < base + len(img) else None
            cells.append(('%08x%s' % (v, '+"' + s[:24] if s else '')) if v is not None else '--')
        print('%08x: %s' % (p, ' '.join(cells)))
