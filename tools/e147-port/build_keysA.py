#!/usr/bin/env python3
"""Experiment "keys-A": give the OM-3 firmware the OM-1's GPIO key-matrix bank.

    python -I build_keysA.py [--candidate CAND.BIN] [--reference PORT.BIN] [--out OUT.BIN]

Input: the OM-3 port candidate (default e147port-out/build/E1431900-OM3PORT.BIN) and the reference
E146->E143 port (the source of the proven table; default firmware-contrast/OM1-2-PORT-VERSION.BIN).

What it does (main block only; all asserted against the input first):
  1. 0x6031e910 (1776 B of 0xFF, the loaded tail of section 1, zero static references):
     write the OM-1's 16 key-matrix records -- 192 bytes copied byte-for-byte from the reference
     port's table at 0x60238f0c (== OM-1 v1.9's table at 0x602241d0, checked), i.e. the table the
     working port scans on this very body: pins 18,47,20,48,49,108,25,131 as group 1's bits 0..7.
  2. The single word at 0x603595f4: 0x60240938 -> 0x6031e910. That word is the key init's bank-A
     table for body variant 0 (the variant the working E146 port settles on, on this body; the key
     init reads POINTER[variant+1] from the array at 0x603595f0). The array is SHARED: its other
     entries are the UI_IN group structure's lists -- among them the mode dial's entry table
     (0x60240ab0) -- so only this one word is changed. If this body picks a variant other than 0,
     bank A stays OM-3's and nothing else happens.
  3. 0x6017a14a a5 0d -> a5 10, 0x6017a1b4 a0 0d -> a0 10, 0x6017a267 aa 0d -> aa 10: the key init's
     three loop bounds, 13 records (OM-3) -> 16 (OM-1/OM-1 II).

What this covers: the GPIO bank only -- on the OM-1 that bank carries OK, shutter-full (S2), AF-ON
and the monitor open/close sense. The arrow pad, MENU, PLAY, INFO and the live-view button are the
expander bank, whose driver the OM-3 firmware does not have (report section 12); those stay dead.
"""
import argparse
import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'om-emu' / 'tools'))
import olyfw  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BASE = 0x60021020
CAVE = 0x6031e910
REF_TABLE = 0x60238f0c                      # in the E146-build main block (the reference port)
PTR_TABLE = 0x603595f4                      # key init's bank-A word for variant 0 (POINTER[variant+1] of the shared array)
OLD_PTRS = [0x60240938]
COUNT_SITES = [(0x6017a14a, 'a50d', 'a510'), (0x6017a1b4, 'a00d', 'a010'), (0x6017a267, 'aa0d', 'aa10')]


def sha(b):
    return hashlib.sha256(b).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--candidate', default=str(ROOT / 'e147port-out/build/E1431900-OM3PORT.BIN'))
    ap.add_argument('--reference', default=str(ROOT / 'firmware-contrast/OM1-2-PORT-VERSION.BIN'))
    ap.add_argument('--out', default=str(ROOT / 'e147port-out/build/E1431900-OM3PORT-keysA.BIN'))
    a = ap.parse_args()

    craw = Path(a.candidate).read_bytes()
    cblocks, cend = olyfw.walk(craw)
    if cend != len(craw) or len(cblocks) != 6 or not all(b[1]['cksum_ok'] for b in cblocks):
        raise SystemExit(f'{a.candidate}: not the candidate container')
    if sha(craw) != '4041d9e4c82ed580816c11d4f5ca717e17b0179226a8ae412363d71ad0a25014':
        raise SystemExit(f'{a.candidate}: sha256 is not the candidate build (expected 4041d9e4...)')
    body = bytearray(cblocks[0][2])

    rraw = Path(a.reference).read_bytes()
    rblocks, _ = olyfw.walk(rraw)
    rmain = rblocks[0][2]
    if sha(rmain) != '9c43cf0ff5ef7a972ca5dc14470bc49f42e15cfb145b4de6d346bd5a87f8a610':
        raise SystemExit(f'{a.reference}: main block sha256 mismatch (expected the reference port\'s block)')
    table = rmain[REF_TABLE - BASE:REF_TABLE - BASE + 192]
    # cross-check against E146-official's and OM-1 v1.9's own tables (byte-exact, checked in analysis)
    for img, at, label in ((ROOT / 'e147port-out/blk/e146_blk0.bin', 0x60238f0c, 'OM-1 II v1.3'),
                           (ROOT / 'e147port-out/blk/e143_blk0.bin', 0x602241d0, 'OM-1 v1.9')):
        if img.exists() and bytes(img.read_bytes()[at - BASE:at - BASE + 192]) != table:
            raise SystemExit(f'the table differs from {label}\'s -- aborting')
    print(f'table: 16 records from {a.reference} @ {REF_TABLE:#x} (== OM-1 v1.9 @ 0x602241d0)')

    changed = set()
    old_body = bytes(body)
    off = CAVE - BASE
    if body[off:off + 192] != b'\xff' * 192:
        raise SystemExit(f'cave {CAVE:#x}: expected 192 FF, found {bytes(body[off:off+8]).hex()}...')
    body[off:off + 192] = table
    changed.update(off + k for k in range(192))

    for k, old in enumerate(OLD_PTRS):
        p = PTR_TABLE - BASE + 4 * k
        have = int.from_bytes(body[p:p + 4], 'little')
        if have != old:
            raise SystemExit(f'pointer {PTR_TABLE:#x}[{k}]: expected {old:#x}, found {have:#x}')
        body[p:p + 4] = CAVE.to_bytes(4, 'little')
        changed.update(range(p, p + 4))

    for addr, old, new in COUNT_SITES:
        o = addr - BASE
        if body[o:o + 2] != bytes.fromhex(old):
            raise SystemExit(f'{addr:#x}: expected {old}, found {bytes(body[o:o+2]).hex()}')
        body[o:o + 2] = bytes.fromhex(new)
        changed.update(range(o, o + 2))
    body = bytes(body)
    changed = {i for i in range(len(body)) if body[i] != old_body[i]}

    # rebuild block 0 with the candidate's own head/tail (checksum recomputed)
    off0, hd, _ = cblocks[0]
    head = craw[off0:off0 + 32]
    tail0 = bytearray(craw[off0 + 32 + hd['len']:off0 + 64 + hd['len']])
    tail0[0x1c:0x20] = b'\0\0\0\0'
    enc = olyfw.scramble(body)
    cks = (-(olyfw.sum32(head) + olyfw.sum32(body) + olyfw.sum32(tail0))) & 0xFFFFFFFF
    tail0[0x1c:0x20] = cks.to_bytes(4, 'little')
    out = head + enc + bytes(tail0) + craw[off0 + 64 + hd['len']:]
    assert len(out) == len(craw)

    vraw = out
    vblocks, vend = olyfw.walk(vraw)
    assert vend == len(vraw) and len(vblocks) == 6 and all(b[1]['cksum_ok'] for b in vblocks)
    vbody = vblocks[0][2]
    diff = {i for i in range(len(vbody)) if vbody[i] != cblocks[0][2][i]}
    assert diff == changed, 'unexpected extra changes'
    for n in range(1, 6):
        assert vraw[vblocks[n][0]:vblocks[n][0] + 32 + vblocks[n][1]['len'] + 32] == \
               craw[cblocks[n][0]:cblocks[n][0] + 32 + cblocks[n][1]['len'] + 32]
    Path(a.out).write_bytes(vraw)
    print(f'wrote {a.out} ({len(vraw)} bytes) sha256 {sha(vraw)}')
    print(f'main block sha256 {sha(vbody)}; {len(diff)} bytes changed '
          f'(192 table + 3 pointer bytes + 3 loop-bound bytes = the bytes that actually differ)')
    print('covers: the GPIO bank (OK / shutter-full / AF-ON / monitor sense). '
          'The expander bank (arrows, MENU, PLAY, INFO, live-view button) is NOT fixed by this.')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
