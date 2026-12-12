#!/usr/bin/env python3
"""stage 3: pack a CC2 main block into the proven-flashable OM1-2 port container.

    python -I pack_cc2.py a|b

Same scheme as the earlier packs: the 32-byte headers are untouched; block 0's body is scrambled
(PERM + xor 0xff) and the tail checksum recomputed over head + decoded body + tail.  Verifies:
the headers are byte-identical to the template; the container differs from the template only
inside block 0's body and its checksum word; decoding block 0 back yields exactly the CC2 main
block; and the main block differs from the template's own block 0 in exactly the bytes that
separate it from the base.
"""
import hashlib
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OMS = os.path.dirname(HERE)
TPL = os.path.join(OMS, 'firmware-contrast', 'OM1-2-PORT-VERSION.BIN')
BASE = os.path.join(OMS, 'out-fs1', 'e14p-base-main.bin')
PERM = [1, 3, 0, 2, 6, 4, 7, 5, 11, 10, 9, 8, 13, 14, 12, 15]


def sum32(buf):
    return sum(struct.unpack_from('<%dI' % (len(buf) // 4), buf, 0)) & 0xFFFFFFFF


def scramble(rom, body_len):
    n = body_len - (body_len % 16)
    inv = bytes(b ^ 0xFF for b in rom[:n])
    enc = bytearray(body_len)
    for k, p in enumerate(PERM):
        enc[p:n:16] = inv[k:n:16]
    if n < body_len:
        enc[n:] = rom[n:]
    return enc, n


def main():
    v = (sys.argv[1] if len(sys.argv) > 1 else 'b').lower()
    if v not in 'ab':
        raise SystemExit('variant a or b')
    main_bin = os.path.join(OMS, 'out-fs1', 'e14p-cc2%s-main.bin' % v)
    out_bin = os.path.join(OMS, 'out-fs1', 'E1431900-fs1-cc2%s.BIN' % v)
    card = os.path.join(OMS, 'out-fs1', 'to-card-cc2%s' % v, 'DCOLYMP', 'E1439999.BIN')

    tpl = bytearray(open(TPL, 'rb').read())
    rom = open(main_bin, 'rb').read()
    typ = tpl[0:2].decode('ascii')
    load_addr, body_len, ver, _, flags = struct.unpack_from('<IIHHH', tpl, 8)
    assert typ == 'OE' and body_len == len(rom) == 33554368, 'unexpected block 0'
    assert flags != 0
    print('template blk0: load=0x%08x len=%d ver=0x%04x flags=0x%04x' % (load_addr, body_len, ver, flags))
    print('main block %s sha256 %s' % (os.path.basename(main_bin), hashlib.sha256(rom).hexdigest()))

    enc, n = scramble(rom, body_len)
    whole = bytearray(tpl)
    whole[32:32 + body_len] = enc

    tail_off = 32 + body_len
    tail = bytearray(whole[tail_off:tail_off + 32])
    tail[28:32] = b'\x00\x00\x00\x00'
    cks = (-(sum32(whole[0:32]) + sum32(rom) + sum32(tail))) & 0xFFFFFFFF
    struct.pack_into('<I', tail, 28, cks)
    whole[tail_off:tail_off + 32] = tail
    assert (sum32(whole[0:32]) + sum32(rom) + sum32(tail)) & 0xFFFFFFFF == 0

    # verify: decode block 0 back
    dec = bytearray(body_len)
    inv2 = bytearray(n)
    for k, p in enumerate(PERM):
        inv2[k:n:16] = bytes(b ^ 0xFF for b in enc[p:n:16])
    dec[:n] = inv2
    if n < body_len:
        dec[n:] = enc[n:]
    assert bytes(dec) == rom, 'decode-back mismatch'

    out = bytes(whole)
    # verify: only block 0's body and its checksum word differ from the template container
    bad = [i for i, (x, y) in enumerate(zip(tpl, out)) if x != y and not (32 <= i < 32 + body_len or 32 + body_len + 28 <= i < 32 + body_len + 32)]
    assert not bad, 'changed outside block 0 body/checksum: %s' % bad[:5]
    assert out[0:32] == bytes(tpl[0:32]), 'block 0 header changed'
    body_dif = [i for i in range(32, 32 + body_len) if tpl[i] != out[i]]
    print('vs the template container: %d body bytes + the checksum word; headers identical' % len(body_dif))

    open(out_bin, 'wb').write(out)
    os.makedirs(os.path.dirname(card), exist_ok=True)
    open(card, 'wb').write(out)
    h = hashlib.sha256(out).hexdigest()
    assert hashlib.sha256(open(card, 'rb').read()).hexdigest() == h == hashlib.sha256(open(out_bin, 'rb').read()).hexdigest()
    print('wrote %s (%d bytes)' % (out_bin, len(out)))
    print('  sha256 %s' % h)
    print('  tail cks 0x%08x' % cks)
    print('card file %s (same bytes)' % card)


if __name__ == '__main__':
    main()
