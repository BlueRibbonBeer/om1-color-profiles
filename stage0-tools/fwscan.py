#!/usr/bin/env python3
"""Find the code sites that name setting ids or other 16-bit immediates, by encoding (stage 0; read-only).

The settings getter takes the id in d0 (`mov ID,d0; call getter`), other code compares or adds. By the assembler's own
encodings (stage0-tools/tc_try.sh):
    mov  imm8 ,Dn   80+5n id      mov  imm8 ,An   90+5n id       cmp imm8 ,Dn   a0+5n id
    mov  imm16,Dn   2c+n id16     mov  imm16,An   24+n id16      cmp imm16,Dn   fa c8+4n id16
    add  imm8 ,Dn   28+n id       add  imm16,Dn   fa c0+n id16
    btst imm8 ,Dn   f8 ec+n id      btst imm16,Dn  fa ec+3n id16
A hit is then read with dis.py.  Byte patterns match data too: the caller list tells code from tables.

    python fwscan.py <main block> <id[,id...]> [--ops mov,cmp,add,btst] [--regs d0,d1,d2,d3,a0,a1,a2,a3] [--calls FILE]
    python fwscan.py <main block> --calls            > calls.tsv      (every call / jmp the image holds, by encoding)
addresses are runtime (base 0x60021020 unless --base).
"""
import struct
import sys

BASE = 0x60021020


def forms(ops, regs):
    out = []
    dn = {r: i for i, r in enumerate(['d0', 'd1', 'd2', 'd3'])}
    an = {r: i for i, r in enumerate(['a0', 'a1', 'a2', 'a3'])}
    for r in regs:
        if r in dn and 'mov' in ops:
            out += [('mov imm8,d%d' % dn[r], lambda v, n=dn[r]: bytes([0x80 + 5 * n, v & 255]) if v < 256 else None),
                    ('mov imm16,d%d' % dn[r], lambda v, n=dn[r]: bytes([0x2c + n]) + struct.pack('<H', v))]
        if r in an and 'mov' in ops:
            out += [('mov imm8,a%d' % an[r], lambda v, n=an[r]: bytes([0x90 + 5 * n, v & 255]) if v < 256 else None),
                    ('mov imm16,a%d' % an[r], lambda v, n=an[r]: bytes([0x24 + n]) + struct.pack('<H', v))]
        if r in dn and 'cmp' in ops:
            out += [('cmp imm8,d%d' % dn[r], lambda v, n=dn[r]: bytes([0xa0 + 5 * n, v & 255]) if v < 256 else None),
                    ('cmp imm16,d%d' % dn[r], lambda v, n=dn[r]: bytes([0xfa, 0xc8 + n]) + struct.pack('<H', v))]
        if r in dn and 'add' in ops:
            out += [('add imm8,d%d' % dn[r], lambda v, n=dn[r]: bytes([0x28 + n, v & 255]) if v < 256 else None),
                    ('add imm16,d%d' % dn[r], lambda v, n=dn[r]: bytes([0xfa, 0xc0 + n]) + struct.pack('<H', v))]
        if r in dn and 'btst' in ops:
            out += [('btst imm8,d%d' % dn[r], lambda v, n=dn[r]: bytes([0xf8, 0xec + n, v & 255]) if v < 256 else None),
                    ('btst imm16,d%d' % dn[r], lambda v, n=dn[r]: bytes([0xfa, 0xec + 3 * n]) + struct.pack('<H', v))]
    return out


def scan(img, ids, ops, regs, base):
    res = []
    for v in ids:
        for name, mk in forms(ops, regs):
            pat = mk(v)
            if not pat:
                continue
            o = img.find(pat)
            while o >= 0:
                res.append((base + o, v, name, img[o:o + 10].hex(' ')))
                o = img.find(pat, o + 1)
    return sorted(res)


def calls(img, base):
    """call / jmp targets by encoding: dd rel32 (call32), cd rel16 (call16), dc rel32, cc rel8, d4 rel8 (jmp rel8)."""
    n = len(img)
    out = []
    for o in range(n - 7):
        op = img[o]
        if op == 0xdd:
            t = o + 7 + struct.unpack_from('<i', img, o + 1)[0]
            if 0 <= t < n:
                out.append((base + o, 'call32', base + t, 'dd %08x %02x %02x' % (struct.unpack_from('<I', img, o + 1)[0], img[o + 5], img[o + 6])))
        elif op == 0xdc:
            t = o + 5 + struct.unpack_from('<i', img, o + 1)[0]
            if 0 <= t < n:
                out.append((base + o, 'jmp32', base + t, 'dc %08x' % struct.unpack_from('<I', img, o + 1)[0]))
    return out


def main(argv):
    img = open(argv[0], 'rb').read()
    base = BASE
    if '--base' in argv:
        base = int(argv[argv.index('--base') + 1], 16)
    if '--calls' in argv and len([a for a in argv if not a.startswith('--')]) == 1:
        for a, kind, t, raw in calls(img, base):
            print('%08x\t%s\t%08x\t%s' % (a, kind, t, raw))
        return
    ids = [int(x) for x in argv[1].split(',')]
    ops = ['mov', 'cmp', 'add', 'btst']
    regs = ['d0', 'd1', 'd2', 'd3', 'a0', 'a1', 'a2', 'a3']
    if '--ops' in argv:
        ops = argv[argv.index('--ops') + 1].split(',')
    if '--regs' in argv:
        regs = argv[argv.index('--regs') + 1].split(',')
    for a, v, name, raw in scan(img, ids, ops, regs, base):
        print('%08x  %-5d %-14s %s' % (a, v, name, raw))


if __name__ == '__main__':
    main(sys.argv[1:])
