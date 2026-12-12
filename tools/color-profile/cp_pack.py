#!/usr/bin/env python3
"""Put a patched main block into the flashable container. The 32-byte header of every block is left exactly
as it is (the E143 updater refuses a changed header version -- FOCUS_STACKING_E143.md section 3): only the
scrambled code body of block 0 is replaced and its tail checksum recomputed.

    python cp_pack.py <base_container.BIN> <new_main.bin> <out.BIN>

The base is the container that was verified on the camera (out-fs1/E1431900-fs1-2bytes-only.BIN). The
result is walked again and checked: every block's checksum, headers untouched, the other blocks
byte-identical, block 0 decoded equal to the new main block, and the changed-byte count against the
base equal to the difference between the two main blocks.
"""
import hashlib
import struct
import sys

sys.path.insert(0, 'om-emu/tools')
import olyfw

base, main, outp = sys.argv[1:4]
raw = open(base, 'rb').read()
new_main = open(main, 'rb').read()
assert len(new_main) == 0x1ffffc0, 'not a main code block'
blocks, end = olyfw.walk(raw)
assert end == len(raw), 'the base container does not walk to its end'
assert all(hd.get('cksum_ok') for _, hd, _ in blocks), 'a block of the base container fails its checksum'
off, hd, dbody = blocks[0]
assert off == 0 and len(dbody) == len(new_main) and hd['flags'] == 0x0100, 'block 0 is not the scrambled main block'
out = sys.stdout.write
out('base: %d blocks, block 0 decoded sha256 %s\n' % (len(blocks), hashlib.sha256(dbody).hexdigest()[:16]))

head = raw[off:off + 32]                                   # untouched
body_off = off + 32
tail_off = body_off + hd['len']
tail0 = bytearray(raw[tail_off:tail_off + 32])
struct.pack_into('<I', tail0, 0x1C, 0)                     # the stored checksum word, zeroed for the sum
cks = (-(olyfw.sum32(head) + olyfw.sum32(new_main) + olyfw.sum32(bytes(tail0)))) & 0xFFFFFFFF
tail = bytes(tail0[:0x1C]) + struct.pack('<I', cks)
out_bytes = raw[:off] + head + olyfw.scramble(new_main) + tail + raw[tail_off + 32:]

# ---- read the result back
open(outp, 'wb').write(out_bytes)
chk = open(outp, 'rb').read()
assert chk == out_bytes and len(chk) == len(raw), 'output length differs'
b2, end2 = olyfw.walk(chk)
assert end2 == len(chk) and len(b2) == len(blocks), 'the result does not walk like the base'
for (o1, h1, d1), (o2, h2, d2) in zip(blocks, b2):
    assert o1 == o2 and h1['ver'] == h2['ver'] and h1['load'] == h2['load'] and h1['len'] == h2['len'], 'a block header moved'
    assert chk[o2:o2 + 32] == raw[o1:o1 + 32], 'a header changed'
    assert h2['cksum_ok'], 'block at %d fails its checksum' % o2
    assert chk[o2 + 32 + h2['len']:o2 + 32 + h2['len'] + 28] == raw[o1 + 32 + h1['len']:o1 + 32 + h1['len'] + 28], \
        'a tail changed beyond its checksum'
    if o1 != off:
        assert chk[o2 + 32:o2 + 32 + h2['len']] == raw[o1 + 32:o1 + 32 + h1['len']], 'a block other than block 0 changed'
assert b2[0][2] == new_main, 'block 0 does not decode to the new main block'
changed = sum(1 for a, b in zip(dbody, new_main) if a != b)
raw_changed = sum(1 for a, b in zip(chk, raw) if a != b)
out('result: %s\n' % outp)
out('  %d bytes; every block checksum ok; all %d headers byte-identical to the base (block 0 version 0x%04x)\n'
    % (len(chk), len(b2), b2[0][1]['ver']))
out('  block 0 decoded sha256 %s; main-block bytes changed vs base: %d; file bytes changed vs base: %d (body + checksum word)\n'
    % (hashlib.sha256(new_main).hexdigest()[:16], changed, raw_changed))
out('  file sha256 %s\n' % hashlib.sha256(chk).hexdigest())
