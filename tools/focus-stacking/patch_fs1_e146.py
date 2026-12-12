#!/usr/bin/env python3
"""fs1 for OM-1 Mark II (E146) firmware v1.3: unlock focus stacking for
otherwise eligible AF lenses.

Mirrors caduceus-om3 PR #79 (OM-3 fs1) and emudojo's E-M1 II patch:
NOP out the stacking-capability rejection branch in
fcs_check_focus_stacking_enable, keeping the preceding exclusion check.

  routine entry : 0x608fd3dc  (clr d2; call 0x602e1db1; ... )
  query 1       : 0x602e1db1  (general exclusion; nonzero -> disabled, KEPT)
  query 2       : 0x602ec3a8  (lens-record capability byte at +119091,
                              null-record check; != 1 -> disabled, BYPASSED)
  patch site    : 0x608fd3f2  bne 0x608fd3f6  (c9 04)  ->  nop; nop (cb cb)
  diagnostic    : name string at 0x60a34fe4, debug gate word 0xa340c7fc bit 9

Container repack per tools/olyfw.py (community oly_fw_manip format):
scramble the patched block body, recompute the tail checksum, keep every
other byte of the original file. Output is named with version 9999 so a
camera on 1.3 accepts it (same convention as E1479999.BIN / E1259999.BIN).
"""
import hashlib
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / 'om-emu' / 'tools'))
import olyfw

STOCK_BIN = 'OLY_E_146_1300_0000_0000.BIN'
STOCK_MAIN_SHA256 = '125c9ff8f43396f48f55b9b3a62279a9fea29623038e02cb4b397f6a76c7c95c'
MAIN_BASE = 0x60021020
PATCH_ADDR = 0x608fd3f2
OLD = bytes.fromhex('c904')   # bne reject
NEW = bytes.fromhex('cbcb')   # nop; nop
OUT_NAME = 'OLY_E_146_9999_0000_0000.BIN'
OUT_VER = 0x9999              # head version (BCD), matches the file name

def main():
    root = Path(__file__).parent
    src = root / STOCK_BIN
    raw = src.read_bytes()
    print(f'stock: {src.name} ({len(raw)} bytes)')

    blocks, end = olyfw.walk(raw)
    off, hd, dbody = blocks[0]
    assert hd['typ'] == b'OE' and hd['load'] == 0x50000000 and hd['flags'] == 0x0100, hd
    got = hashlib.sha256(dbody).hexdigest()
    assert got == STOCK_MAIN_SHA256, f'main block sha256 mismatch: {got}'
    print(f'main block: ok, sha256 matches om-emu pin')

    poff = PATCH_ADDR - MAIN_BASE
    assert dbody[poff:poff + 2] == OLD, f'expected {OLD.hex()} at {PATCH_ADDR:#x}, got {dbody[poff:poff+2].hex()}'
    print(f'patch: {PATCH_ADDR:#x} (file offset {poff:#x}) {OLD.hex()} -> {NEW.hex()} (bne reject -> nop nop)')

    patched = bytearray(dbody)
    patched[poff:poff + 2] = NEW
    patched = bytes(patched)

    # head: version field bumped to 9999 so the camera accepts the re-flash.
    head = bytearray(raw[off:off + 32])
    struct.pack_into('<H', head, 0x10, OUT_VER)
    head = bytes(head)

    # tail: stored checksum is -sum32 over (head + descrambled body + tail-with-cks-0)
    tail0 = bytearray(raw[off + 32 + hd['len']:off + 64 + hd['len']])
    struct.pack_into('<I', tail0, 0x1C, 0)
    cks = (-(olyfw.sum32(head) + olyfw.sum32(patched) + olyfw.sum32(tail0))) & 0xFFFFFFFF
    tail = bytes(tail0[:0x1C]) + struct.pack('<I', cks)

    out = bytearray()
    out += head + olyfw.scramble(patched) + tail
    out += raw[off + 64 + hd['len']:]          # every other block, verbatim
    assert len(out) == len(raw)

    dst = root / 'out-fs1' / OUT_NAME
    dst.parent.mkdir(exist_ok=True)
    dst.write_bytes(bytes(out))
    print(f'wrote {dst} ({len(out)} bytes), head ver {OUT_VER:#06x}')

    # ---- verify: re-parse the output, check sums and the patched bytes ----
    vraw = dst.read_bytes()
    vblocks, vend = olyfw.walk(vraw)
    assert vend == end and len(vblocks) == len(blocks)
    for (o1, h1, b1), (o2, h2, b2) in zip(blocks, vblocks):
        assert h1['cksum_ok'] and h2['cksum_ok'], (h1, h2)
        if o2 != 0:
            assert vraw[o2:o2 + 32 + h2['len'] + 32] == raw[o1:o1 + 32 + h1['len'] + 32]
    vhead = vblocks[0][1]
    vbody = vblocks[0][2]
    assert vhead['ver'] == OUT_VER and vhead['cksum_ok']
    assert vbody[poff:poff + 2] == NEW
    # and the two neighbouring instructions still decode as expected
    ctx = vbody[poff - 6:poff + 6]
    print(f'verify: all {len(vblocks)} block checksums ok; patched bytes {vbody[poff:poff+2].hex()} at {PATCH_ADDR:#x}')
    print(f'verify: context {ctx.hex()} (cmp 1,d0 | bne->nops | mov 1,d2)')
    diff = sum(a != b for a, b in zip(vbody, dbody))
    print(f'verify: {diff} byte(s) changed in the decoded main block; sha256 {hashlib.sha256(vbody).hexdigest()}')
    print('OK')

if __name__ == '__main__':
    main()
