#!/usr/bin/env python3
"""Compact instruction table from a whole-image objdump dump (stage 0; read-only; run in WSL: python3 -I tokenize.py ...).

    tokenize.py <dis-XXX.txt> <out.tbl>
record (12 bytes, little-endian): u32 addr | u8 len | u8 b0 | u8 b1 | u8 kind | u8 0 | u32 target
kind: 0 instruction, 1 call, 2 jmp / branch, 3 .byte (objdump found no instruction there); target: the call's or branch's.
objdump shows at most four bytes per line; a longer instruction's rest follows on bytes-only lines.
"""
import re
import struct
import sys

LINE = re.compile(rb'\s*([0-9a-f]+):\t((?:[0-9a-f]{2}\s)*)(.*)')
CALL = re.compile(rb'^(calls?)\s+0x([0-9a-f]+)')
JMP = re.compile(rb'^(jmp|bra|b[a-z]{2})\s+0x([0-9a-f]+)')
BYTE = re.compile(rb'^\.byte')


def main(src, dst):
    out, cur, n, total = bytearray(), None, 0, 0
    with open(src, 'rb') as f:
        for ln in f:
            m = LINE.match(ln)
            if not m:
                continue
            rest = m.group(3).strip()
            if not rest:                                   # continuation bytes of the current instruction
                if cur is not None:
                    cur[1] += m.group(2).count(b' ') if b' ' in m.group(2) else len(m.group(2)) // 2
                continue
            if cur is not None:
                out += struct.pack('<IBBBBBI', *cur[:2], *cur[2:3], *cur[3:4], cur[4], 0, cur[5])
                n += 1
            bs = m.group(2).split()
            kind, tgt = 0, 0
            c = CALL.match(rest)
            if c:
                kind, tgt = 1, int(c.group(2), 16)
            else:
                j = JMP.match(rest)
                if j:
                    kind, tgt = 2, int(j.group(2), 16)
                elif BYTE.match(rest):
                    kind = 3
            cur = [int(m.group(1), 16), len(bs), int(bs[0], 16), int(bs[1], 16) if len(bs) > 1 else 0, kind, tgt]
            total += len(bs)
    if cur is not None:
        out += struct.pack('<IBBBBBI', cur[0], cur[1], cur[2], cur[3], cur[4], 0, cur[5])
        n += 1
    open(dst, 'wb').write(out)
    print('%s: %d instructions, %d bytes, -> %s (%d B)' % (src, n, total, dst, len(out)))


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
