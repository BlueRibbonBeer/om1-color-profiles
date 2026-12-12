"""Find "editor type records": a small u32 key followed by a run of rising code pointers.

    python -I fw_editors.py [--min 6] [--lo 0x60800000] [--hi 0x61700000] <block.bin> <base_hex> [<block.bin> <base_hex> ...]
The Picture Mode screen's rows use these records (56 bytes each in E147: key, init, child_get, Up, Down, Left, Right,
..., event, INFO; a new record starts after two zero words).  Prints, per image, every record's runtime address,
its key (decimal and hex) and how many code pointers follow.
"""
import struct
import sys

opts = {'--min': 6, '--lo': 0x60800000, '--hi': 0x61700000}
args = sys.argv[1:]
pos = []
while args:
    if args[0] in opts:
        opts[args[0]] = int(args[1], 0)
        args = args[2:]
    else:
        pos.append(args.pop(0))
pairs = [(pos[i], int(pos[i + 1], 16)) for i in range(0, len(pos) - len(pos) % 2, 2)]


def u32(img, o):
    return struct.unpack_from('<I', img, o)[0] if 0 <= o <= len(img) - 4 else 0


for path, base in pairs:
    img = open(path, 'rb').read()
    found = []
    for o in range(0, len(img) - 100, 2):
        key = u32(img, o)
        if not 0x100 <= key < 0x4000 or u32(img, o - 4) not in (0, key - 1):
            continue
        n, last = 0, 0
        while opts['--lo'] <= u32(img, o + 4 + 4 * n) < opts['--hi'] and u32(img, o + 4 + 4 * n) > last:
            last = u32(img, o + 4 + 4 * n)
            n += 1
        if n >= opts['--min']:
            found.append((o + base, key, n, u32(img, o + 4)))
    print('=== %s: %d records of the shape [key, >=%d rising code pointers]' % (path.replace('\\', '/').split('/')[-1], len(found), opts['--min']))
    for a, key, n, f1 in found:
        print('  @%x key=%d (0x%x) ptrs=%d first=%x' % (a, key, key, n, f1))
