#!/usr/bin/env python3
"""The firmware's own setting names (stage 0, read-only).

Container block 2 (flags 0x0106, the large-data block) holds 52-byte records, NUL-padded, whose index is the setting
id: `MODE_DRIVE` (id 0) ... `MODE_LABEL_PLAT_END` (docs/om1-settings-spec.md section 10). Ids are per body.

usage: names.py <block2.bin> [regex] [first last]      list id -> name (all, or those matching regex)
       names.py --diff <block2 A> <block2 B> [regex]   names of A that B lacks, and of B that A lacks
       names.py --same <block2 A> <block2 B> [regex]   names both have, with their ids in each
Run with `python -I`.
"""
import re
import sys

REC = 52


def table(path):
    b = open(path, 'rb').read()
    i = b.find(b'MODE_DRIVE\0')
    while i >= 0:
        names, k = [], i
        while k + REC <= len(b):
            name = b[k:k + REC].split(b'\0')[0]
            if not name.startswith(b'MODE_'):
                break
            names.append(name.decode('latin1'))
            k += REC
        if len(names) > 1000 and names[-1] == 'MODE_LABEL_PLAT_END':
            return names
        i = b.find(b'MODE_DRIVE\0', i + 1)
    raise SystemExit('no name table in ' + path)


def main(argv):
    mode = argv[0] if argv and argv[0].startswith('--') else None
    args = [a for a in argv if not a.startswith('--')]
    rx = re.compile(args[-1]) if (mode and len(args) > 2) or (not mode and len(args) >= 2) else None
    if mode is None:
        names = table(args[0])
        print(f'{len(names)} names in {args[0]}')
        first, last = (0, len(names))
        if len(args) >= 3:
            first, last = int(args[1], 0), int(args[2], 0) + 1
        for i, n in enumerate(names):
            if first <= i < last and (rx is None or rx.search(n)):
                print(f'{i:5d} {n}')
        return
    a, b = table(args[0]), table(args[1])
    ia = {n: i for i, n in reversed(list(enumerate(a)))}      # first record of a name
    ib = {n: i for i, n in reversed(list(enumerate(b)))}
    print(f'A {args[0]}: {len(a)} names; B {args[1]}: {len(b)} names')
    keep = (lambda n: rx is None or rx.search(n))
    if mode in ('--diff', '--same'):
        if mode == '--diff':
            print('--- names only in A ---')
            for i, n in enumerate(a):
                if n not in ib and keep(n):
                    print(f'A {i:5d} {n}')
            print('--- names only in B ---')
            for i, n in enumerate(b):
                if n not in ia and keep(n):
                    print(f'B {i:5d} {n}')
        else:
            print('--- names in both: id_A id_B name (only where the ids differ) ---')
            for i, n in enumerate(a):
                if n in ib and ib[n] != i and keep(n):
                    print(f'{i:5d} {ib[n]:5d} {n}')


if __name__ == '__main__':
    main(sys.argv[1:])
