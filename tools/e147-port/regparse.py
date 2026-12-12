#!/usr/bin/env python3
"""Extract the "registration entries" of a firmware init module from dis.py output.

The module is a long list of
    mov imm,a0 / d0 / d1 / a1 ...;  mov d0,(4,sp) ...;  call F,[regs],N
so every call carries one entry {target, a0, d0, d1, a1, stack args}. This reads the
text that `dis.py` printed and prints one line per call with the immediates that were
still live. Unknown (clobbered) values print as '?'.

    python -I regparse.py FILE [--key d1,a1] [--from ADDR] [--to ADDR]
"""
import argparse
import re
import sys

LINE = re.compile(r'^(0x[0-9a-f]+)\s+([0-9a-f]+)\s+(\S+)\s*(.*)$')
REGS = ('d0', 'd1', 'd2', 'd3', 'a0', 'a1', 'a2', 'a3')


def parse(lines):
    regs = {r: None for r in REGS}
    stack = {}
    out = []
    for ln in lines:
        m = LINE.match(ln.rstrip('\n'))
        if not m:
            continue
        addr, bs, mn, ops = m.group(1), m.group(2), m.group(3), m.group(4).strip()
        o = re.findall(r'\([^)]*\)|[^,]+', ops) if ops else []
        if mn == 'call':
            tgt = int(o[0], 16)
            out.append(dict(addr=int(addr, 16), fn=tgt, a0=regs['a0'], d0=regs['d0'], d1=regs['d1'], a1=regs['a1'],
                            d2=regs['d2'], d3=regs['d3'], a2=regs['a2'], a3=regs['a3'],
                            args=tuple(stack.get(k) for k in range(4, 40, 4))))
            regs = {r: None for r in REGS}
            stack = {}
            continue
        if mn == 'jmp' or mn.startswith('ret'):
            # control flow leaves the straight-line block: what follows is a new block
            continue
        if mn == 'clr' and o and o[0] in REGS:
            regs[o[0]] = 0
            continue
        if mn == 'mov' and len(o) == 2:
            src, dst = o
            if re.fullmatch(r'0x[0-9a-f]+', src) and dst in REGS:
                regs[dst] = int(src, 16)
                continue
            msp = re.fullmatch(r'\((\d+),sp\)', dst)
            if msp and src in ('d0', 'd1', 'd2', 'd3') and regs[src] is not None:
                stack[int(msp.group(1))] = regs[src]
                continue
        # anything else: clobber the destination register when we recognise it
        if o:
            dst = o[-1]
            if dst in REGS:
                regs[dst] = None
            msp = re.fullmatch(r'\((\d+),sp\)', dst)
            if msp:
                stack.pop(int(msp.group(1)), None)
    return out


def fmt(v):
    return '   ?' if v is None else f'{v:#x}'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('file')
    ap.add_argument('--from', dest='lo', type=lambda x: int(x, 0), default=0)
    ap.add_argument('--to', dest='hi', type=lambda x: int(x, 0), default=1 << 32)
    a = ap.parse_args()
    lines = [ln for ln in open(a.file, encoding='utf-8') if ln.startswith('0x')]
    for e in parse(lines):
        if not (a.lo <= e['addr'] < a.hi):
            continue
        args = ' '.join('?' if v is None else f'{v:#x}' for v in e['args'])
        print(f"{e['addr']:#010x} fn={e['fn']:#x} a0={fmt(e['a0'])} d0={fmt(e['d0'])} d1={fmt(e['d1'])} "
              f"a1={fmt(e['a1'])} d2={fmt(e['d2'])} d3={fmt(e['d3'])} a2={fmt(e['a2'])} a3={fmt(e['a3'])} | {args}")


if __name__ == '__main__':
    main()
