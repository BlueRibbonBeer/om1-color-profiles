#!/usr/bin/env python3
"""Walk one or more Olympus .BIN containers and compare them block by block.

usage: python -I fwblocks.py A.BIN [B.BIN ...]
Prints every block's head fields, checksum state and sha256 of the decoded
body, so two containers can be lined up by load address.
"""
import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'om-emu' / 'tools'))
import olyfw  # noqa: E402


def describe(path):
    raw = Path(path).read_bytes()
    blocks, end = olyfw.walk(raw)
    rows = []
    for off, hd, body in blocks:
        raw_head = raw[off:off + 32]
        raw_tail = raw[off + 32 + hd['len']:off + 64 + hd['len']]
        rows.append(dict(
            off=off, typ=hd['typ'].decode(), model=hd['model'], load=hd['load'],
            len=hd['len'], ver=hd['ver'], flags=hd['flags'],
            pad1=int.from_bytes(raw_head[4:8], 'little'),
            pad2=int.from_bytes(raw_head[0x12:0x14], 'little'),
            pad3=raw_head[0x16:0x1c].hex(), ok=hd['cksum_ok'],
            head=raw_head.hex(), tail=raw_tail.hex(),
            sha=hashlib.sha256(body).hexdigest()[:16] if body is not None else None,
            body=body))
    return rows, end, len(raw)


def main():
    for path in sys.argv[1:]:
        rows, end, size = describe(path)
        print(f'== {path}  size={size} parsed_to={end:#x} blocks={len(rows)}')
        for r in rows:
            print(f"  @{r['off']:#010x} {r['typ']} model={r['model']} load={r['load']:#010x} "
                  f"len={r['len']:#010x} ver={r['ver']:#06x} flags={r['flags']:#06x} "
                  f"pad1={r['pad1']:#x} pad2={r['pad2']:#x} pad3={r['pad3']} ok={r['ok']} sha={r['sha']}")
            print(f"      head {r['head']}")
            print(f"      tail {r['tail']}")


if __name__ == '__main__':
    main()
