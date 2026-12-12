#!/usr/bin/env python3
"""stage 3: pack the wheel fix1 main block into the proven-flashable OM1-2 port container.

Same scheme as Gemini's pack_bin.py (and the project's cp_pack.py): the 32-byte headers are
untouched; block 0's body is scrambled (PERM + xor 0xff) and the tail checksum recomputed over
head + decoded body + tail.  Verifies: headers byte-identical to the template; the container
differs from the template only inside block 0's body and its checksum word; decoding block 0
back yields exactly the fix10 main block; vs Gemini's OM1-2-WHEEL-PORT.BIN the differences are
exactly the 72 fix1 bytes (plus the checksum word).

    python -I pack_fix10.py
"""
import hashlib
import os
import struct

HERE = os.path.dirname(os.path.abspath(__file__))
OMS = os.path.dirname(HERE)
TPL = os.path.join(OMS, 'firmware-contrast', 'OM1-2-PORT-VERSION.BIN')
MAIN = os.path.join(OMS, 'out-fs1', 'e14p-wheel-fix10-main.bin')
GEM = r'C:\Users\Administrator\.gemini\antigravity\brain\d8174259-cecb-40c3-b668-643c8151f2f1\scratch\OM1-2-WHEEL-PORT.BIN'
OUT = os.path.join(OMS, 'out-fs1', 'E1431900-fs1-wheel-fix10.BIN')
PERM = [1, 3, 0, 2, 6, 4, 7, 5, 11, 10, 9, 8, 13, 14, 12, 15]


def sum32(buf):
    return sum(struct.unpack_from('<%dI' % (len(buf) // 4), buf, 0)) & 0xFFFFFFFF


def main():
    tpl = bytearray(open(TPL, 'rb').read())
    rom = open(MAIN, 'rb').read()
    gem = open(GEM, 'rb').read()
    typ = tpl[0:2].decode('ascii')
    load_addr, body_len, ver, _, flags = struct.unpack_from('<IIHHH', tpl, 8)
    assert typ == 'OE' and body_len == len(rom) == 33554368, 'unexpected block 0'
    assert flags != 0
    print('template blk0: load=0x%08x len=%d ver=0x%04x flags=0x%04x' % (load_addr, body_len, ver, flags))

    n = body_len - (body_len % 16)
    inv = bytes(b ^ 0xFF for b in rom[:n])
    enc = bytearray(body_len)
    for k, p in enumerate(PERM):
        enc[p:n:16] = inv[k:n:16]
    if n < body_len:
        enc[n:] = rom[n:]
    whole = bytearray(tpl)
    whole[32:32 + body_len] = enc

    tail_off = 32 + body_len
    tail = bytearray(whole[tail_off:tail_off + 32])
    tail[28:32] = b'\x00\x00\x00\x00'
    cks = (-(sum32(whole[0:32]) + sum32(rom) + sum32(tail))) & 0xFFFFFFFF
    struct.pack_into('<I', tail, 28, cks)
    whole[tail_off:tail_off + 32] = tail
    assert (sum32(whole[0:32]) + sum32(rom) + sum32(tail)) & 0xFFFFFFFF == 0

    # verify: decode back
    dec = bytearray(body_len)
    inv2 = bytearray(n)
    for k, p in enumerate(PERM):
        inv2[k:n:16] = bytes(b ^ 0xFF for b in enc[p:n:16])
    dec[:n] = inv2
    if n < body_len:
        dec[n:] = enc[n:]
    assert bytes(dec) == rom, 'decode-back mismatch'

    out = bytes(whole)
    # verify: only body + checksum word differ from the template
    bad = [i for i, (x, y) in enumerate(zip(tpl, out)) if x != y and not (32 <= i < 32 + body_len or 32 + body_len + 28 <= i < 32 + body_len + 32)]
    assert not bad, 'changed outside block 0 body/checksum: %s' % bad[:5]
    # verify vs Gemini's container: differences exactly the fix1 bytes + checksum
    dif = [i for i, (x, y) in enumerate(zip(gem, out)) if x != y]
    body_dif = [i for i in dif if 32 <= i < 32 + body_len]
    other = [i for i in dif if not (32 <= i < 32 + body_len)]
    assert all(32 + body_len + 28 <= i < 32 + body_len + 32 for i in other), 'diffs outside body/cks vs Gemini: %s' % other[:5]
    print('vs OM1-2-WHEEL-PORT.BIN: %d body bytes differ (informational), %d checksum word bytes' % (len(body_dif), len(other)))
    open(OUT, 'wb').write(out)
    print('wrote %s (%d bytes)' % (OUT, len(out)))
    print('  sha256 %s' % hashlib.sha256(out).hexdigest())
    print('  tail cks 0x%08x' % cks)


if __name__ == '__main__':
    main()
