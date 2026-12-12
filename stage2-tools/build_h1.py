#!/usr/bin/env python3
"""stage 2, build H1: the picture-mode page's rows become editable inside Color Profile 1..3 and Monochrome Profile 1..3.

What the firmware does with a row (all found in the simulator, plan section 12.27):
  * the page picks a row list by the picture-mode VALUE (setting 111's UI value) through a 54-entry jump table
    (0x61502574, `cmp 53,d0` at 0x611ae228); 54..59 fell to the default {111, 866};
  * for a row item 7 / 8 / 130 / 131 the page asks a small resolver "which setting does this item mean in this mode":
    a {u32 mode value, u32 setting id} table per role, linearly searched, 0 when the mode is not in it;
  * the row is "dial changes its value" only when that setting id is in a list (table C, 0x614fd39a, 187 ids), and
    "drawn with a scale" only when it is in another (table B, 0x614fd0d8, 139 ids) -- both hold the stock family ids
    (118..127 ...), so an unresolved row (id 0) is neither.
So for the profiles every row resolved to 0 and the dial moved the cursor instead of changing a value.

This build changes DATA only, plus ten immediate operands:
  1. the jump table is copied (54 -> 60 entries) into the segment-1 cave; 54..56 -> stub_colour {111, 7, 8},
     57..59 -> stub_mono {111, 7, 8, 130, 131}; `cmp 53` -> `cmp 59`, the table pointer -> the copy;
  2. the sharpness, contrast, filter and colour resolver tables are copied and extended:
       54/55/56 -> 903/904/905 (sharp), 906/907/908 (contrast)
       57/58/59 -> 968/969/970 (sharp), 971/972/973 (contrast), 981/982/983 (filter), 978/979/980 (colour)
     the four table pointers and counts point at the copies;
  3. tables B and C are copied and extended with those 18 ids; pointers and counts follow.
The two stubs (26 bytes of code) sit after the stage-1 hook's code in the segment-1 cave 0x6030f05b.
The stage-1 refresh hook is untouched: it already copies the current set's values into the effective settings.

    python -I build_h1.py            -> out-fs1/e14p-h1-main.bin (+ /root/fw/e14p-h1-main.bin for the simulator)
"""
import hashlib
import os
import struct
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OMS = os.path.dirname(HERE)
B = 0x60021020
SRC = os.path.join(OMS, 'out-fs1', 'e14p-cp3g-main.bin')
SRC_SHA = '24ad76a83f5fd415a47b840264a3cef4183f693b60188dd75562093b2224176f'
CAVE, CAVE_LEN = 0x603106e0, 3776            # segment 1, data area, all 0xFF
STUB_CAVE = 0x6030f3f0                        # segment 1, after the stage-1 code (which ends here)
BODY = 0x1ffffc0

# stock tables
JUMP, JUMP_N = 0x61502574, 54
T_SHARP, T_CONTRAST, T_FILTER, T_COLOR = 0x61505630, 0x61505690, 0x615057b0, 0x615057d8
T_SHARP_N = T_CONTRAST_N = 6
T_FILTER_N = T_COLOR_N = 4
TAB_B, TAB_B_N = 0x614fd0d8, 139
TAB_C, TAB_C_N = 0x614fd39a, 187

# (value -> the current set's setting) -- the firmware's own names: MODE_COLOR_CREATOR_2_SHARP_SET1..3, ..._CONTRAST_SET1..3,
# MODE_MONOCHROME_CREATOR_SHARP_SET1..3, ..._CONTRAST_SET1..3, ..._MONOTONEFILTER_SET1..3, ..._MONOTONECOLOR_SET1..3
COLOR_VALUES = (54, 55, 56)
MONO_VALUES = (57, 58, 59)
NEW_SHARP = {54: 903, 55: 904, 56: 905, 57: 968, 58: 969, 59: 970}
NEW_CONTRAST = {54: 906, 55: 907, 56: 908, 57: 971, 58: 972, 59: 973}
NEW_FILTER = {57: 981, 58: 982, 59: 983}
NEW_COLOR = {57: 978, 58: 979, 59: 980}
NEW_IDS = [903, 904, 905, 906, 907, 908, 968, 969, 970, 971, 972, 973, 978, 979, 980, 981, 982, 983]

def pairs(img, base, n):
    return [struct.unpack_from('<II', img, base - B + 8 * i) for i in range(n)]


def u16s(img, base, n):
    return list(struct.unpack_from('<%dH' % n, img, base - B))


def main():
    img = bytearray(open(SRC, 'rb').read())
    if hashlib.sha256(img).hexdigest() != SRC_SHA:
        raise SystemExit('not the cp3g main block')
    if len(img) != BODY:
        raise SystemExit('not a main block')
    names = {}
    for line in open(os.path.join(OMS, 'stage0-tools', 'names-e146.tsv'), encoding='utf-8'):
        parts = line.split()
        if len(parts) == 2:
            names[int(parts[0])] = parts[1]
    for i in NEW_IDS:
        if not names.get(i, '').startswith('MODE_'):
            raise SystemExit('setting %d has no name in the firmware table' % i)
    for want in (('MODE_COLOR_CREATOR_2_SHARP_SET1', 903), ('MODE_COLOR_CREATOR_2_CONTRAST_SET3', 908),
                 ('MODE_MONOCHROME_CREATOR_SHARP_SET1', 968), ('MODE_MONOCHROME_CREATOR_CONTRAST_SET3', 973),
                 ('MODE_MONOCHROME_CREATOR_MONOTONECOLOR_SET1', 978), ('MODE_MONOCHROME_CREATOR_MONOTONEFILTER_SET3', 983)):
        if names.get(want[1]) != want[0]:
            raise SystemExit('setting %d is %r, expected %s' % (want[1], names.get(want[1]), want[0]))

    # ---- the new data, laid out in the cave (each table 4-byte aligned) ----
    blob = bytearray()
    where = {}

    def put(key, data, align=4):
        while len(blob) % align:
            blob.append(0)
        where[key] = CAVE + len(blob)
        blob.extend(data)

    jump = [struct.unpack_from('<I', img, JUMP - B + 4 * i)[0] for i in range(JUMP_N)]
    jump += [STUB_CAVE] * len(COLOR_VALUES) + [STUB_CAVE + 13] * len(MONO_VALUES)      # the two stubs, fixed places
    put('jump', b''.join(struct.pack('<I', v) for v in jump))
    put('sharp', b''.join(struct.pack('<II', *p) for p in pairs(img, T_SHARP, T_SHARP_N) + [(k, NEW_SHARP[k]) for k in COLOR_VALUES + MONO_VALUES]))
    put('contrast', b''.join(struct.pack('<II', *p) for p in pairs(img, T_CONTRAST, T_CONTRAST_N) + [(k, NEW_CONTRAST[k]) for k in COLOR_VALUES + MONO_VALUES]))
    put('filter', b''.join(struct.pack('<II', *p) for p in pairs(img, T_FILTER, T_FILTER_N) + [(k, NEW_FILTER[k]) for k in MONO_VALUES]))
    put('color', b''.join(struct.pack('<II', *p) for p in pairs(img, T_COLOR, T_COLOR_N) + [(k, NEW_COLOR[k]) for k in MONO_VALUES]))
    c_old = u16s(img, TAB_C, TAB_C_N)
    b_old = u16s(img, TAB_B, TAB_B_N)
    put('tabC', struct.pack('<%dH' % (TAB_C_N + len(NEW_IDS)), *(c_old + NEW_IDS)), 2)
    put('tabB', struct.pack('<%dH' % (TAB_B_N + len(NEW_IDS)), *(b_old + NEW_IDS)), 2)
    put('list_colour', struct.pack('<3I', 111, 7, 8))
    put('list_mono', struct.pack('<5I', 111, 7, 8, 130, 131))
    if any(i in c_old or i in b_old for i in NEW_IDS):
        raise SystemExit('one of the new ids is already in table B or C')
    if len(blob) > CAVE_LEN - 2 * 4:
        raise SystemExit('the data (%d bytes) does not fit the cave (%d)' % (len(blob), CAVE_LEN))

    # ---- the two stubs: the linker script names the lists where the data put them ----
    os.makedirs(os.path.join(HERE, 'build'), exist_ok=True)
    ld = os.path.join(HERE, 'build', 'stubs_h1.gen.ld')
    open(ld, 'w', encoding='utf-8', newline='\n').write(
        'SECTIONS { .text 0x%08x : { *(.text) } }\ncont = 0x611ae281;\nlist_colour = 0x%08x;\nlist_mono = 0x%08x;\n' % (
            STUB_CAVE, where['list_colour'], where['list_mono']))
    r = subprocess.run(['wsl', '-u', 'root', '--', 'bash', '/mnt/c/Users/Administrator/Desktop/OMS/stage2-tools/asm_h1.sh'],
                       capture_output=True, text=True, encoding='utf-8', errors='replace')
    sys.stdout.write(r.stdout)
    if r.returncode != 0:
        sys.stderr.write(r.stderr)
        raise SystemExit('assembling the stubs failed')
    stubs = open(os.path.join(HERE, 'build', 'stubs_h1.bin'), 'rb').read()
    # verify the stubs: mov list,a3 ; mov count,d0 ; jmp cont (a JMP's displacement is relative to its own address)
    for at, count, lst in ((STUB_CAVE, 3, where['list_colour']), (STUB_CAVE + 13, 5, where['list_mono'])):
        o = at - STUB_CAVE
        head = bytes([0xFC, 0xDF]) + struct.pack('<I', lst) + bytes([0x80, count])
        rel = struct.unpack_from('<i', stubs, o + 9)[0]
        if stubs[o:o + 8] != head or stubs[o + 8] != 0xDC or (at + 8 + rel) & 0xFFFFFFFF != 0x611AE281:
            raise SystemExit('stub at 0x%08x is not what was asked for: %s' % (at, stubs.hex(' ')))
    stub_colour, stub_mono = STUB_CAVE, STUB_CAVE + 13
    if len(stubs) != 26:
        raise SystemExit('the stubs are %d bytes, expected 26' % len(stubs))

    # ---- apply ----
    new = bytearray(img)

    def poke(addr, old, rep):
        o = addr - B
        if bytes(new[o:o + len(old)]) != old:
            raise SystemExit('0x%08x holds %s, expected %s' % (addr, bytes(new[o:o + len(old)]).hex(' '), old.hex(' ')))
        new[o:o + len(rep)] = rep

    # data: the six jump-table entries that did not exist, then the blob and the stubs into their caves
    # (the six new jump-table entries were laid out with the table: stub_colour x3, stub_mono x3)
    if img[CAVE - B:CAVE - B + CAVE_LEN] != b'\xff' * CAVE_LEN:
        raise SystemExit('the data cave is not all 0xFF')
    if img[STUB_CAVE - B:STUB_CAVE - B + 26] != b'\xff' * 26:
        raise SystemExit('the stub cave is not all 0xFF')
    new[CAVE - B:CAVE - B + len(blob)] = blob
    new[STUB_CAVE - B:STUB_CAVE - B + len(stubs)] = stubs
    # code: ten immediates
    poke(0x611ae228, bytes.fromhex('a035'), bytes.fromhex('a03b'))                               # cmp 53 -> 59
    poke(0x611ae22f, struct.pack('<I', JUMP), struct.pack('<I', where['jump']))                 # jump table pointer
    poke(0x611b381a, struct.pack('<I', T_SHARP), struct.pack('<I', where['sharp']))
    poke(0x611b382c, bytes([T_SHARP_N]), bytes([T_SHARP_N + 6]))
    poke(0x611b387c, struct.pack('<I', T_CONTRAST), struct.pack('<I', where['contrast']))
    poke(0x611b388e, bytes([T_CONTRAST_N]), bytes([T_CONTRAST_N + 6]))
    poke(0x611b3a04, struct.pack('<I', T_FILTER), struct.pack('<I', where['filter']))
    poke(0x611b3a16, bytes([T_FILTER_N]), bytes([T_FILTER_N + 3]))
    poke(0x611b3a66, struct.pack('<I', T_COLOR), struct.pack('<I', where['color']))
    poke(0x611b3a78, bytes([T_COLOR_N]), bytes([T_COLOR_N + 3]))
    poke(0x611a282d, struct.pack('<I', TAB_B), struct.pack('<I', where['tabB']))
    poke(0x611a2843, struct.pack('<H', TAB_B_N), struct.pack('<H', TAB_B_N + len(NEW_IDS)))
    poke(0x611a2874, struct.pack('<I', TAB_C), struct.pack('<I', where['tabC']))
    poke(0x611a28d5, struct.pack('<H', TAB_C_N), struct.pack('<H', TAB_C_N + len(NEW_IDS)))

    new = bytes(new)
    diff = [i for i, (x, y) in enumerate(zip(img, new)) if x != y]
    allowed = [(CAVE - B, CAVE - B + len(blob)), (STUB_CAVE - B, STUB_CAVE - B + len(stubs))] + \
              [(a - B, a - B + len(r)) for a, o, r in [
                  (0x611ae229, 0, b'\xa0\x3b'), (0x611ae22f, 0, b'\0\0\0\0'), (0x611b381a, 0, b'\0\0\0\0'), (0x611b382c, 0, b'\0'),
                  (0x611b387c, 0, b'\0\0\0\0'), (0x611b388e, 0, b'\0'), (0x611b3a04, 0, b'\0\0\0\0'), (0x611b3a16, 0, b'\0'),
                  (0x611b3a66, 0, b'\0\0\0\0'), (0x611b3a78, 0, b'\0'), (0x611a282d, 0, b'\0\0\0\0'), (0x611a2843, 0, b'\0\0'),
                  (0x611a2874, 0, b'\0\0\0\0'), (0x611a28d5, 0, b'\0\0')]]
    if any(not any(lo <= i < hi for lo, hi in allowed) for i in diff):
        raise SystemExit('bytes changed outside the caves and the fourteen immediates')
    out = os.path.join(OMS, 'out-fs1', 'e14p-h1-main.bin')
    open(out, 'wb').write(new)
    print('main block %s  sha256 %s' % (out, hashlib.sha256(new).hexdigest()))
    print('data %d bytes at 0x%08x; stubs %d bytes at 0x%08x; %d bytes differ from cp3g' % (len(blob), CAVE, len(stubs), STUB_CAVE, len(diff)))
    for k in ('jump', 'sharp', 'contrast', 'filter', 'color', 'tabC', 'tabB', 'list_colour', 'list_mono'):
        print('   %-11s 0x%08x' % (k, where[k]))
    subprocess.run(['wsl', '-u', 'root', '--', 'bash', '-c', 'cp /mnt/c/Users/Administrator/Desktop/OMS/out-fs1/e14p-h1-main.bin /root/fw/e14p-h1-main.bin'], check=True)


if __name__ == '__main__':
    main()
