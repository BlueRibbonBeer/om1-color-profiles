#!/usr/bin/env python3
"""Extract the decoded blocks of an Olympus container into a directory.

usage: python -I fwextract.py CONTAINER.BIN OUTDIR TAG
Writes OUTDIR/TAG_blkN.bin (decoded body, without head/tail) and
OUTDIR/TAG_heads.txt (the 32-byte heads and tails, hex, per block).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'om-emu' / 'tools'))
import olyfw  # noqa: E402


def main():
    src, outdir, tag = sys.argv[1:4]
    raw = Path(src).read_bytes()
    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    blocks, end = olyfw.walk(raw)
    lines = [f'{src} size={len(raw)} parsed_to={end:#x} blocks={len(blocks)}']
    for n, (off, hd, body) in enumerate(blocks):
        (out / f'{tag}_blk{n}.bin').write_bytes(body)
        head = raw[off:off + 32]
        tail = raw[off + 32 + hd['len']:off + 64 + hd['len']]
        lines.append(f'blk{n} off={off:#x} load={hd["load"]:#010x} len={hd["len"]:#x} '
                     f'ver={hd["ver"]:#06x} flags={hd["flags"]:#06x} model={hd["model"]} ok={hd["cksum_ok"]}')
        lines.append(f'   head {head.hex()}')
        lines.append(f'   tail {tail.hex()}')
    (out / f'{tag}_heads.txt').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print('\n'.join(lines))


if __name__ == '__main__':
    main()
