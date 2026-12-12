#!/usr/bin/env python3
"""fs1 for OM-1 (E143): unlock focus stacking for otherwise eligible AF lenses.

Input E1439999.BIN is NOT byte-identical to the official v1.9 release pinned by
om-emu (main block sha eb0e8e4e... vs pin 7f791611...): it already carries some
unknown modification(s). This script only adds the 2-byte focus-stacking unlock;
every other byte of the decoded main block is preserved. The focus-stacking
routine region was verified unmodified before patching (c9 04 still at the site).

Same routine layout as E146 v1.3 (the two builds share this code verbatim):
  routine fcs_check_focus_stacking_enable 0x608fd3dc, string 0x60a34fe4
  query1 0x602e1db1 (exclusion, kept)     query2 0x602ec3a8 (lens +119091)
  patch site 0x608fd3f2: c904 (bne reject) -> cbcb (nop nop)
"""
import hashlib
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / 'om-emu' / 'tools'))
import olyfw

STOCK_BIN = 'E1439999.BIN'
INPUT_MAIN_SHA256 = 'eb0e8e4ece47db42d67d652d0ac66c798169624d27e734053cfebaff24de5984'  # this file's main block, as verified
MAIN_BASE = 0x60021020
PATCH_ADDR = 0x608fd3f2
OLD = bytes.fromhex('c904')
NEW = bytes.fromhex('cbcb')
OUT_VER = 0x9999              # head version (BCD): matches the 9999 file name, lets a 1.9 body accept it

def main():
    root = Path(__file__).parent
    src = root / STOCK_BIN
    raw = src.read_bytes()
    print(f'input: {src.name} ({len(raw)} bytes)')

    blocks, end = olyfw.walk(raw)
    off, hd, dbody = blocks[0]
    assert hd['typ'] == b'OE' and hd['load'] == 0x50000000 and hd['flags'] == 0x0100, hd
    got = hashlib.sha256(dbody).hexdigest()
    assert got == INPUT_MAIN_SHA256, f'main block sha256 mismatch: {got} (expected this file\'s {INPUT_MAIN_SHA256})'
    print(f'main block: sha256 matches this input file (note: differs from official v1.9 pin 7f791611...)')

    poff = PATCH_ADDR - MAIN_BASE
    assert dbody[poff:poff + 2] == OLD, f'expected {OLD.hex()} at {PATCH_ADDR:#x}, got {dbody[poff:poff+2].hex()}'
    print(f'patch: {PATCH_ADDR:#x} (file offset {poff:#x}) {OLD.hex()} -> {NEW.hex()} (bne reject -> nop nop)')

    patched = bytearray(dbody)
    patched[poff:poff + 2] = NEW
    patched = bytes(patched)

    head = bytearray(raw[off:off + 32])
    struct.pack_into('<H', head, 0x10, OUT_VER)
    head = bytes(head)

    tail0 = bytearray(raw[off + 32 + hd['len']:off + 64 + hd['len']])
    struct.pack_into('<I', tail0, 0x1C, 0)
    cks = (-(olyfw.sum32(head) + olyfw.sum32(patched) + olyfw.sum32(tail0))) & 0xFFFFFFFF
    tail = bytes(tail0[:0x1C]) + struct.pack('<I', cks)

    out = bytearray()
    out += head + olyfw.scramble(patched) + tail
    out += raw[off + 64 + hd['len']:]
    assert len(out) == len(raw)

    dst = root / 'out-fs1' / 'E1439999.BIN'
    dst.parent.mkdir(exist_ok=True)
    dst.write_bytes(bytes(out))
    print(f'wrote {dst} ({len(out)} bytes), head ver {OUT_VER:#06x}')

    # ---- verify ----
    vraw = dst.read_bytes()
    vblocks, vend = olyfw.walk(vraw)
    assert vend == end and len(vblocks) == len(blocks)
    for (o1, h1, b1), (o2, h2, b2) in zip(blocks, vblocks):
        assert h1['cksum_ok'] and h2['cksum_ok'], (h1, h2)
        if o2 != 0:
            assert vraw[o2:o2 + 32 + h2['len'] + 32] == raw[o1:o1 + 32 + h1['len'] + 32]
    vbody = vblocks[0][2]
    assert vblocks[0][1]['ver'] == OUT_VER and vblocks[0][1]['cksum_ok']
    assert vbody[poff:poff + 2] == NEW
    ctx = vbody[poff - 6:poff + 6]
    diff = sum(a != b for a, b in zip(vbody, dbody))
    print(f'verify: all {len(vblocks)} block checksums ok; patched bytes {vbody[poff:poff+2].hex()} at {PATCH_ADDR:#x}')
    print(f'verify: context {ctx.hex()} (cmp 1,d0 | bne->nops | mov 1,d2)')
    print(f'verify: {diff} byte(s) changed in the decoded main block; sha256 {hashlib.sha256(vbody).hexdigest()}')
    print('OK')

if __name__ == '__main__':
    main()
