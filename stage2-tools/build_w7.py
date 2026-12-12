#!/usr/bin/env python3
"""stage 4, build W7: H3 plus two rows on the Color Profile 1..3 page that edit the twelve colour zones.

What the page gets (row list {111, 7, 8} -> {111, 7, 8, 131, 131}):
  * row 4 (the cursor):  setting 615, the classic Color Creator's hue 0..29, used here only to remember a position;
                        the twelve zones are the twelve spans of that range (2 or 3 steps each, table ztab);
  * row 5 (the value):   the saturation (-5..+5) of the zone the cursor is in: setting 921 + 12 * set + zone.
Both rows are item 7 (the stock Sharpness row: a signed-number display), so they look and step like that row.  The
resolver chooser reaches an item's resolver through the hash table 0x61505DF8 (key = item - 6); the entry for key 1
now points at the code in code_w7.s, which behaves as the stock stub outside the Color Profiles and on rows 0..2.  Turning the cursor triggers the page
refresh (615 joins the post-write list), so the value row shows the new zone's value at once.

Changes against H3:
  data cave 0x603106e0:  the five-entry list (0x60310bf4), the hue -> zone table (0x60310c10),
                        table C copy grown by 37 ids (0x60310c40, 242), table B copy grown by 37 ids (0x60310e28, 194),
                        the post-write id list grown by 37 ids (0x60310fb0, 55 ids);
  code cave 0x6030f05b:  the new stub (0x6030f480), after the stage-2 code;
  immediates:            stub_colour's list address and count; the table B / C pointers and counts (four);
                        the post-write list address; the hash table's one function pointer (0x61505E04).
Nothing else: the stage-1 and stage-2 hooks are as in H3 (the stage-2 id list at 0x6030f458 stays, unused).

    python -I build_w7.py            -> out-fs1/e14p-w7-main.bin (+ /root/fw/e14p-w7-main.bin)
"""
import hashlib
import os
import re
import struct
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OMS = os.path.dirname(HERE)
B = 0x60021020
SRC = os.path.join(OMS, 'out-fs1', 'e14p-h3-main.bin')
SRC_SHA = '2f47ec7ee9af805aad6ef9dcc5f78d4c1a2ab73452aef1d2e20f7bd6be7e9705'
CODE_CAVE, CODE_END = 0x6030f480, 0x6030f5a0       # after the stage-2 code (its id list ends at 0x6030f47e)
NEW_LIST, ZTAB, NEW_C, NEW_B, NEW_IDS_AT = 0x60310bf4, 0x60310c10, 0x60310c40, 0x60310e28, 0x60310fb0
OLD_B, OLD_B_N = 0x60310a9a, 157
OLD_C, OLD_C_N = 0x60310900, 205
NEW_IDS = [615] + list(range(921, 957))
STUB_COLOUR = 0x6030f3f0
OLD_LIST, OLD_COUNT = 0x60310bd4, 3
HASH_SLOT = 0x61505e04                             # 0x61505DF8 + 1 * 8 + 4: the function for key 1 (item 7)
OLD_SLOT_FN = 0x611b373c
LIST = (111, 7, 8, 7, 7)
ZONES = [0, 0, 0, 1, 1, 2, 2, 2, 3, 3, 4, 4, 4, 5, 5, 6, 6, 6, 7, 7, 8, 8, 8, 9, 9, 10, 10, 10, 11, 11]


def main():
    img = bytearray(open(SRC, 'rb').read())
    if hashlib.sha256(img).hexdigest() != SRC_SHA:
        raise SystemExit('not the H3 main block')
    old = bytes(img)

    def rd(addr, n):
        return bytes(img[addr - B:addr - B + n])

    def poke(addr, was, now):
        if rd(addr, len(was)) != was:
            raise SystemExit('0x%08x holds %s, expected %s' % (addr, rd(addr, len(was)).hex(' '), was.hex(' ')))
        img[addr - B:addr - B + len(now)] = now

    def free(addr, n):
        if rd(addr, n) != b'\xff' * n:
            raise SystemExit('0x%08x..+0x%x is not free' % (addr, n))

    # ---- tables B and C: the H3 copies plus the new ids ----
    tab_b = list(struct.unpack('<%dH' % OLD_B_N, rd(OLD_B, 2 * OLD_B_N)))
    tab_c = list(struct.unpack('<%dH' % OLD_C_N, rd(OLD_C, 2 * OLD_C_N)))
    if any(i in tab_b or i in tab_c for i in NEW_IDS):
        raise SystemExit('one of the new ids is already in table B or C')
    tab_b += NEW_IDS
    tab_c += NEW_IDS
    # ---- the post-write id list: the H3 list plus the new ids ----
    old_ids_a, old_ids_b = 0x6030f458, 0x6030f47e
    old_ids = list(struct.unpack('<%dH' % ((old_ids_b - old_ids_a) // 2), rd(old_ids_a, old_ids_b - old_ids_a)))
    if old_ids[-1] != 0 or len(old_ids) != 19:
        raise SystemExit('the H3 post-write list is not where the build expects it')
    ids = old_ids[:-1] + NEW_IDS + [0]

    free(NEW_LIST, NEW_IDS_AT + 2 * len(ids) - NEW_LIST)
    img[NEW_LIST - B:NEW_LIST - B + 4 * len(LIST)] = struct.pack('<%dI' % len(LIST), *LIST)
    img[ZTAB - B:ZTAB - B + len(ZONES)] = bytes(ZONES)
    img[NEW_C - B:NEW_C - B + 2 * len(tab_c)] = struct.pack('<%dH' % len(tab_c), *tab_c)
    img[NEW_B - B:NEW_B - B + 2 * len(tab_b)] = struct.pack('<%dH' % len(tab_b), *tab_b)
    img[NEW_IDS_AT - B:NEW_IDS_AT - B + 2 * len(ids)] = struct.pack('<%dH' % len(ids), *ids)

    # ---- the stub ----
    os.makedirs(os.path.join(HERE, 'build'), exist_ok=True)
    ld = os.path.join(HERE, 'build', 'code_w7.gen.ld')
    open(ld, 'w', encoding='utf-8', newline=chr(10)).write(chr(10).join([
        'SECTIONS { .text 0x%08x : { *(.text) } }' % CODE_CAVE,
        'inner = 0x603e75f1;',
        'cont1 = 0x611b3755;',
        'cont_other = 0x611b37a1;',
        'sharpres = 0x611b37d0;',
        'colourres = 0x611b3a1c;',
        'ztab = 0x%08x;' % ZTAB, '']))
    r = subprocess.run(['wsl', '-u', 'root', '--', 'bash', '/mnt/c/Users/Administrator/Desktop/OMS/stage2-tools/asm_s2.sh',
                        'code_w7'], capture_output=True, text=True, encoding='utf-8', errors='replace')
    sys.stdout.write(r.stdout)
    if r.returncode != 0:
        sys.stderr.write(r.stderr)
        raise SystemExit('assembling the new code failed')
    code = open(os.path.join(HERE, 'build', 'code_w7.bin'), 'rb').read()
    if len(code) > CODE_END - CODE_CAVE:
        raise SystemExit('the stub is %d bytes, the cave holds %d' % (len(code), CODE_END - CODE_CAVE))
    free(CODE_CAVE, len(code))
    img[CODE_CAVE - B:CODE_CAVE - B + len(code)] = code

    # ---- immediates ----
    poke(STUB_COLOUR, b'\xfc\xdf' + struct.pack('<I', OLD_LIST), b'\xfc\xdf' + struct.pack('<I', NEW_LIST))
    poke(STUB_COLOUR + 7, bytes([OLD_COUNT]), bytes([len(LIST)]))
    poke(0x611a282d, struct.pack('<I', OLD_B), struct.pack('<I', NEW_B))
    poke(0x611a2843, struct.pack('<H', OLD_B_N), struct.pack('<H', len(tab_b)))
    poke(0x611a2874, struct.pack('<I', OLD_C), struct.pack('<I', NEW_C))
    poke(0x611a28d5, struct.pack('<H', OLD_C_N), struct.pack('<H', len(tab_c)))
    poke(HASH_SLOT, struct.pack('<I', OLD_SLOT_FN), struct.pack('<I', CODE_CAVE))
    needle = b'\xfc\xdc' + struct.pack('<I', old_ids_a)      # MOV imm32,A0 (the post-write hook's `mov ids,a0`)
    sites = [m.start() + B for m in re.finditer(re.escape(needle), bytes(img))]
    if len(sites) != 1 or not (0x6030f3f0 <= sites[0] < 0x6030f458):
        raise SystemExit('the post-write list address is referenced %d times: %s' % (len(sites), [hex(s) for s in sites]))
    poke(sites[0], needle, b'\xfc\xdc' + struct.pack('<I', NEW_IDS_AT))

    # ---- audit: only the caves and the nine immediates differ ----
    new = bytes(img)
    diff = [i for i, (x, y) in enumerate(zip(old, new)) if x != y]
    allowed = [(NEW_LIST - B, NEW_IDS_AT + 2 * len(ids) - B), (CODE_CAVE - B, CODE_CAVE + len(code) - B)]
    allowed += [(a - B, a - B + n) for a, n in [(STUB_COLOUR + 2, 4), (STUB_COLOUR + 7, 1), (0x611a282d, 4), (0x611a2843, 2),
                                                (0x611a2874, 4), (0x611a28d5, 2), (HASH_SLOT, 4), (sites[0] + 2, 4)]]
    stray = [i for i in diff if not any(lo <= i < hi for lo, hi in allowed)]
    if stray:
        raise SystemExit('%d bytes changed outside the caves and the immediates (first at 0x%x)' % (len(stray), stray[0] + B))
    out = os.path.join(OMS, 'out-fs1', 'e14p-w7-main.bin')
    open(out, 'wb').write(new)
    print('list at 0x%08x, zone table at 0x%08x, table C %d ids at 0x%08x, table B %d ids at 0x%08x' % (
        NEW_LIST, ZTAB, len(tab_c), NEW_C, len(tab_b), NEW_B))
    print('post-write list: %d ids at 0x%08x (reference at 0x%08x); stub %d bytes at 0x%08x' % (
        len(ids) - 1, NEW_IDS_AT, sites[0], len(code), CODE_CAVE))
    print('main block %s  sha256 %s  (%d bytes differ from H3)' % (out, hashlib.sha256(new).hexdigest(), len(diff)))
    subprocess.run(['wsl', '-u', 'root', '--', 'bash', '-c',
                    'cp /mnt/c/Users/Administrator/Desktop/OMS/out-fs1/e14p-w7-main.bin /root/fw/e14p-w7-main.bin'], check=True)


if __name__ == '__main__':
    main()
