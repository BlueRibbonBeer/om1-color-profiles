#!/usr/bin/env python3
"""stage 3, CC2: build the main block (base lineage) = the base + the hook jumps + the cave blob + the section end word.

    python -I build_cc2.py a|b
      a  the request block alone (hooks P, M)
      b  and the engine moved to node 11 (hooks P, M, S, G)

Every hook site must still hold the stock bytes the jump replaces; the cave must be free (0xFF).
The first section's end word (0x60045f05) grows from the official 0x6030d000 to 0x60349990, the
value the fix3-10 builds ran with on the body, so the boot loads the cave.  The second end word
stays official.
"""
import hashlib
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OMS = os.path.dirname(os.path.dirname(HERE))
SRC = os.path.join(OMS, 'out-fs1', 'e14p-base-main.bin')
BASE = 0x60021020
CAVE = 0x6030f05b
CAVE_LEN = 1349
SITES = {   # address: (section, the stock bytes the jump replaces, variants)
    0x60540c39: ('hookP', bytes.fromhex('f042a00bc91d'), 'ab'),     # movbu (a2),d0 ; cmp 11,d0 ; bne
    0x60ba9c4f: ('hookM', bytes.fromhex('470c8793f1e2'), 'ab'),     # mov a1,(12,sp) ; mov d1,d3 ; mov a0,a3 ; mov d0,a2
    0x6006356f: ('hookS', bytes.fromhex('9786831e92'), 'b'),        # mov a1,a3 ; mov d1,d2 ; mov d0,d3 ; exthu d2 ; mov a0,a2
    0x60063401: ('hookG', bytes.fromhex('8782b000c912'), 'b'),      # mov d1,d3 ; mov d0,d2 ; cmp 0,a0 ; bne
    0x60463765: ('hookA', bytes.fromhex('fca0308d2ea3'), 'b'),      # mov (0xa32e8d30),a0 : the node's handle accessor
}
END1 = 0x60045f05
END1_OLD, END1_NEW = 0x6030d000, 0x60349990
END2 = 0x60045f0d
SRC_SHA = '9c43cf0ff5ef7a97'


def main():
    v = (sys.argv[1] if len(sys.argv) > 1 else 'b').lower()
    if v not in 'ab':
        raise SystemExit('variant a or b')
    B = os.path.join(HERE, 'build-' + v)
    DST = os.path.join(OMS, 'out-fs1', 'e14p-cc2%s-main.bin' % v)

    data = bytearray(open(SRC, 'rb').read())
    sha = hashlib.sha256(bytes(data)).hexdigest()
    if not sha.startswith(SRC_SHA):
        raise SystemExit('not the base main block: %s' % sha)
    if struct.unpack_from('<I', data, END1 - BASE)[0] != END1_OLD:
        raise SystemExit('section end word 1 is not the official value')
    if struct.unpack_from('<I', data, END2 - BASE)[0] != 0x606f7000:
        raise SystemExit('section end word 2 is not the official value')

    for addr, (sec, stock, vs) in sorted(SITES.items()):
        if v not in vs:
            continue
        blob = open(os.path.join(B, sec + '.bin'), 'rb').read()
        if len(blob) != len(stock):
            raise SystemExit('%s: %d bytes, the jump must fill exactly the %d replaced bytes' % (sec, len(blob), len(stock)))
        o = addr - BASE
        if bytes(data[o:o + len(stock)]) != stock:
            raise SystemExit('0x%08x does not hold the stock bytes: %s' % (addr, bytes(data[o:o + len(stock)]).hex()))
        if blob[0] != 0xdc or (len(stock) == 6 and blob[5] != 0xcb):
            raise SystemExit('%s: not a "jmp rel32" (plus a nop): %s' % (sec, blob.hex()))
        data[o:o + len(stock)] = blob
        rel = struct.unpack_from('<i', blob, 1)[0]
        print('0x%08x: %s -> jmp 0x%08x' % (addr, stock.hex(), (addr + rel) & 0xFFFFFFFF))   # jmp rel32: the opcode's address plus the displacement

    code = open(os.path.join(B, 'text.bin'), 'rb').read()
    if code[0] not in (0x00, 0xFF):
        raise SystemExit('the cave blob does not start with a filler byte: %02x' % code[0])
    code = bytes([0xFF]) + code[1:]       # the one byte before the first instruction stays as in the base
    c = CAVE - BASE
    if bytes(data[c:c + CAVE_LEN]) != b'\xff' * CAVE_LEN:
        raise SystemExit('the cave is not free in the base')
    if len(code) > CAVE_LEN:
        raise SystemExit('cave code %d bytes > %d' % (len(code), CAVE_LEN))
    data[c:c + len(code)] = code
    print('cave 0x%08x: %d B of %d' % (CAVE, len(code), CAVE_LEN))

    struct.pack_into('<I', data, END1 - BASE, END1_NEW)
    print('section end word 1: 0x%08x -> 0x%08x' % (END1_OLD, END1_NEW))

    out = bytes(data)
    open(DST, 'wb').write(out)
    print('wrote %s\n  sha256 %s' % (DST, hashlib.sha256(out).hexdigest()))
    print('  differs from the base in %d bytes' % sum(1 for x, y in zip(open(SRC, 'rb').read(), out) if x != y))


if __name__ == '__main__':
    main()
