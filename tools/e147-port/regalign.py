#!/usr/bin/env python3
"""Align the registration entries (regparse.py output) of one init function in four builds.

    python -I regalign.py REG_E146 REG_PORT REG_E147 REG_E143 LO REF [--from A] [--to B] [--lo147 A] [--hi147 B] ...

REF: the entry address (in stock E146) whose function is the reference; the function
runs to the next `ret` group — simpler: give the address range of the stock E146
function with --from/--to. The other builds' windows are chosen by the caller
(they contain the counterpart function). Entries are aligned on (d1, a1) with
difflib; rows print d0 and the first stack word of each build.
"""
import argparse
import difflib
import re


def load(path, lo, hi):
    out = []
    for ln in open(path, encoding='utf-8'):
        ln = ln.strip().replace('   ?', '?')
        m = re.match(r'(0x[0-9a-f]+) fn=(\S+) a0=(\S+) d0=(\S+) d1=(\S+) a1=(\S+) d2=(\S+) d3=(\S+) a2=(\S+) a3=(\S+) \| (.*)', ln)
        if not m:
            continue
        a = int(m.group(1), 16)
        if lo <= a < hi:
            out.append(dict(addr=a, fn=m.group(2), a0=m.group(3), d0=m.group(4), d1=m.group(5), a1=m.group(6),
                            args=m.group(11).split()))
    return out


def key(e):
    return (e['d1'], e['a1'], e['args'][1] if len(e['args']) > 1 else '?', e['args'][4] if len(e['args']) > 4 else '?')


def cell(e):
    if e is None:
        return '-'
    return f"d0={e['d0']:<11} s0={e['args'][0] if e['args'] else '?':<7}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('files', nargs=4)
    ap.add_argument('--from', dest='lo', type=lambda x: int(x, 0), required=True)
    ap.add_argument('--to', dest='hi', type=lambda x: int(x, 0), required=True)
    ap.add_argument('--w147', nargs=2, type=lambda x: int(x, 0), required=True)
    ap.add_argument('--w143', nargs=2, type=lambda x: int(x, 0), required=True)
    a = ap.parse_args()
    B = 0x60021020
    e146 = load(a.files[0], a.lo, a.hi)
    port = load(a.files[1], a.lo, a.hi)
    e147 = load(a.files[2], a.w147[0], a.w147[1])
    e143 = load(a.files[3], a.w143[0], a.w143[1])
    k146 = [key(e) for e in e146]
    k147 = [key(e) for e in e147]
    k143 = [key(e) for e in e143]
    m147 = difflib.SequenceMatcher(None, k146, k147, autojunk=False)
    m143 = difflib.SequenceMatcher(None, k146, k143, autojunk=False)
    map147, map143 = {}, {}
    for x, y, n in m147.get_matching_blocks():
        for i in range(n):
            map147[x + i] = y + i
    for x, y, n in m143.get_matching_blocks():
        for i in range(n):
            map143[x + i] = y + i
    print(f'E146 {len(e146)} entries, PORT {len(port)}, E147 {len(e147)} (window), E143 {len(e143)} (window); '
          f'aligned to E147 {len(map147)}, to E143 {len(map143)}')
    print('key (d1, a1, s1, s4)                 | E146 stock            | PORT (OM-1)           | E147 stock (OM-3)     | E143 stock (OM-1)')
    for i, e in enumerate(e146):
        p = port[i] if i < len(port) else None
        e7 = e147[map147[i]] if i in map147 else None
        e3 = e143[map143[i]] if i in map143 else None
        changed = p is not None and (p['d0'], p['args']) != (e['d0'], e['args'])
        mark = '*' if changed else ' '
        s1 = e['args'][1] if len(e['args']) > 1 else '?'
        s4 = e['args'][4] if len(e['args']) > 4 else '?'
        if changed or (e7 is not None and e7['d0'] != e['d0']) or (e3 is not None and e3['d0'] != e['d0']):
            print(f"{mark} {e['d1']:<11} {e['a1']:<7} {s1:<7} {s4:<7} | {cell(e)} | {cell(p)} | "
                  f"{(hex(e7['addr']) + ' ' + cell(e7)) if e7 else '-':<40} | {(hex(e3['addr']) + ' ' + cell(e3)) if e3 else '-'}")


if __name__ == '__main__':
    main()
