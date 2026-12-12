"""List C strings in the main block matching a regex (case-insensitive), with the code/data references to each.

    python find_str2.py <main_block.bin> <regex> [max]
"""
import re
import struct
import sys

img = open(sys.argv[1], 'rb').read()
B = 0x60021020
pat = re.compile(sys.argv[2].encode(), re.I)
mx = int(sys.argv[3]) if len(sys.argv) > 3 else 80
seen = set()
n = 0
for m in pat.finditer(img):
    s = img.rfind(b'\x00', 0, m.start()) + 1
    e = img.find(b'\x00', m.end())
    if e < 0 or s in seen or e - s > 160:
        continue
    text = img[s:e]
    if not all(32 <= c < 127 for c in text):
        continue
    seen.add(s)
    n += 1
    if n > mx:
        break
    needle, j, refs = struct.pack('<I', s + B), 0, []
    while True:
        j = img.find(needle, j)
        if j < 0:
            break
        refs.append('%s(%s)' % (hex(j + B), img[j - 2:j].hex()))
        j += 1
    print('%s  %r\n      refs: %s' % (hex(s + B), text.decode('latin1'), ' '.join(refs[:8]) or '-'))
print('%d strings' % len(seen))
