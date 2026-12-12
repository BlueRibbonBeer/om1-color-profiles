#!/usr/bin/env python3
"""Pack e14p-ccwheel-b-main.bin into E1431900-fs1-ccwheel-b.BIN and SD card path."""
import argparse
import hashlib
import os
import struct

HERE = os.path.dirname(os.path.abspath(__file__))
OMS = os.path.dirname(os.path.dirname(HERE))
TPL = os.path.join(OMS, 'firmware-contrast', 'OM1-2-PORT-VERSION.BIN')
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


def main(tpl_path=None, main_path=None, out_path=None, card_path=None):
    tpl_bin = tpl_path or TPL
    main_bin = main_path or os.path.join(OMS, 'out-fs1', 'e14p-ccwheel-b-main.bin')
    out_bin = out_path or os.path.join(OMS, 'out-fs1', 'E1431900-fs1-ccwheel-b.BIN')
    card = card_path or os.path.join(OMS, 'out-fs1', 'to-card-ccwheel-b', 'DCOLYMP', 'E1439999.BIN')

    tpl = bytearray(open(tpl_bin, 'rb').read())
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

    # Verify round-trip decode of block 0
    dec = bytearray(body_len)
    inv2 = bytearray(n)
    for k, p in enumerate(PERM):
        inv2[k:n:16] = bytes(b ^ 0xFF for b in enc[p:n:16])
    dec[:n] = inv2
    if n < body_len:
        dec[n:] = enc[n:]
    assert bytes(dec) == rom, 'decode-back mismatch'

    out = bytes(whole)
    bad = [i for i, (x, y) in enumerate(zip(tpl, out))
           if x != y and not (32 <= i < 32 + body_len or 32 + body_len + 28 <= i < 32 + body_len + 32)]
    assert not bad, 'changed outside block 0 body/checksum: %s' % bad[:5]
    assert out[0:32] == bytes(tpl[0:32]), 'block 0 header changed'
    body_dif = [i for i in range(32, 32 + body_len) if tpl[i] != out[i]]
    print('vs template container: %d body bytes + checksum word; headers identical' % len(body_dif))

    os.makedirs(os.path.dirname(os.path.abspath(out_bin)), exist_ok=True)
    open(out_bin, 'wb').write(out)
    os.makedirs(os.path.dirname(os.path.abspath(card)), exist_ok=True)
    open(card, 'wb').write(out)
    h = hashlib.sha256(out).hexdigest()
    assert hashlib.sha256(open(card, 'rb').read()).hexdigest() == h == hashlib.sha256(open(out_bin, 'rb').read()).hexdigest()
    print('wrote %s (%d bytes)' % (out_bin, len(out)))
    print('  sha256 %s' % h)
    print('  tail cks 0x%08x' % cks)
    print('card file %s (same bytes)' % card)
    return out_bin, card, h, cks


def parse_args(argv=None):
    ap = argparse.ArgumentParser(description='Pack e14p-ccwheel-b-main.bin into a flashable .BIN container')
    ap.add_argument('--template', default=TPL, help='Path to template baseline .BIN container')
    ap.add_argument('--main', default=os.path.join(OMS, 'out-fs1', 'e14p-ccwheel-b-main.bin'), help='Path to patched main block')
    ap.add_argument('--out', default=os.path.join(OMS, 'out-fs1', 'E1431900-fs1-ccwheel-b.BIN'), help='Output .BIN path')
    ap.add_argument('--card', default=os.path.join(OMS, 'out-fs1', 'to-card-ccwheel-b', 'DCOLYMP', 'E1439999.BIN'), help='Output SD card DCOLYMP/E1439999.BIN path')
    return ap.parse_args(argv)


if __name__ == '__main__':
    args = parse_args()
    main(args.template, args.main, args.out, args.card)
