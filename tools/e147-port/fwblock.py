#!/usr/bin/env python3
"""Write one decoded block of a container to a file.

    python -I fwblock.py CONTAINER.BIN FLAGS_HEX OUT.bin

Checks the block's checksum and prints its sha256.
"""
import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'om-emu' / 'tools'))
import olyfw  # noqa: E402

src, flags, dst = sys.argv[1], int(sys.argv[2], 16), Path(sys.argv[3])
blocks, _ = olyfw.walk(Path(src).read_bytes())
hit = [b for b in blocks if b[1]['flags'] == flags]
if len(hit) != 1 or not hit[0][1]['cksum_ok']:
    raise SystemExit(f'{src}: expected exactly one block with flags {flags:#06x} and a good checksum, found {len(hit)}')
off, hd, body = hit[0]
dst.write_bytes(body)
print(f'block flags {flags:#06x} at {off:#x}: model {hd["model"]} len {len(body)} sha256 {hashlib.sha256(body).hexdigest()} -> {dst}')
