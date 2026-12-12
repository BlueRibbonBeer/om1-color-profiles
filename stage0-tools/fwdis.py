#!/usr/bin/env python3
"""Annotated disassembly through WSL's mn10300 objdump (stage 0; read-only).

objdump -b binary shows at most four bytes on a line; the rest of a longer instruction follows on lines that carry
bytes only. This merges them, then annotates addresses (a labels file) and setting ids (a names file).

    python fwdis.py <image> <addr> <len> [<addr> <len> ...] [--ids] [--labels FILE]
    image: e146 | e146cp2 | e147 | e143      (copies in WSL /root/s0, see s0_setup.sh)
    addr: runtime address (base 0x60021020) or +N for a byte count from the previous slice's start

Labels file: lines `0xADDR<TAB>name[<TAB>note]`.  Names file: `names.py <block2>` output (`id name`).
"""
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = 0x60021020
LINE = re.compile(r'^\s*([0-9a-f]+):\s+((?:[0-9a-f]{2}\s)*)(.*)$')
HEAD = re.compile(r'^--- (\S+) (0x[0-9a-f]+) \+0x([0-9a-f]+) ---')


def run(image, slices):
    cmd = ['wsl', '-u', 'root', '--', 'bash', '/mnt/c/Users/Administrator/Desktop/OMS/stage0-tools/w.sh', image]
    for a, n in slices:
        cmd += [hex(a), hex(n)]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace')
    if r.returncode != 0 and not r.stdout:
        sys.stderr.write(r.stderr)
    return r.stdout


def parse(text):
    """-> [(image, slice_addr, [(addr, bytes, text), ...]), ...]"""
    out, cur, ins = [], None, None
    for ln in text.splitlines():
        m = HEAD.match(ln)
        if m:
            cur = (m.group(1), int(m.group(2), 16), [])
            out.append(cur)
            ins = None
            continue
        m = LINE.match(ln)
        if not m or cur is None:
            continue
        a, bs, rest = int(m.group(1), 16), m.group(2).split(), re.sub(r'\s+', ' ', m.group(3).strip())
        if rest:
            ins = [a, list(bs), rest]
            cur[2].append(ins)
        elif ins is not None:                         # continuation: the rest of the instruction's bytes
            ins[1] += bs
    return out


def load_labels(path):
    lab = {}
    if path and os.path.exists(path):
        for ln in open(path, encoding='utf-8'):
            p = ln.rstrip('\n').split('\t')
            if len(p) >= 2 and p[0].startswith('0x'):
                lab.setdefault(int(p[0], 16), p[1])
    return lab


def load_names(path):
    names = {}
    if path and os.path.exists(path):
        for ln in open(path, encoding='utf-8'):
            p = ln.split()
            if len(p) == 2 and p[0].isdigit():
                names[int(p[0])] = p[1]
    return names


def main(argv):
    image = argv[0]
    slices, opts = [], []
    i, last = 1, None
    while i < len(argv):
        a = argv[i]
        if a.startswith('--'):
            opts.append(a)
            i += 1
            continue
        if a.startswith('+'):
            slices.append((last, int(a[1:], 16)))
        else:
            last = int(a, 16)
            slices.append((last, int(argv[i + 1], 16)))
            i += 1
        i += 1
    labels = load_labels(os.path.join(HERE, 'labels-%s.tsv' % image.replace('cp2', '')))
    names = load_names(os.path.join(HERE, 'names-%s.tsv' % image.replace('cp2', '')))
    with_ids = '--ids' in opts
    num = re.compile(r'0x([0-9a-f]+)|(?<![\w.])(\d+)(?![\w.])')
    for img, saddr, ins in parse(run(image, slices)):
        if not ins:
            print('--- %s 0x%x: nothing' % (img, saddr))
            continue
        print('--- %s 0x%x +0x%x ---' % (img, saddr, {a: n for a, n in slices}.get(saddr, 0)))
        for a, bs, text in ins:
            notes = []
            for m in num.finditer(text):
                v = int(m.group(1), 16) if m.group(1) else int(m.group(2))
                if v in labels and m.group(1):
                    notes.append(labels[v])
                elif m.group(2) and with_ids and v in names and v >= 100 and v not in labels:
                    notes.append('= ' + names[v])
            print('%08x  %-18s %-36s%s' % (a, ' '.join(bs), text, ('; ' + ' | '.join(dict.fromkeys(notes))) if notes else ''))


if __name__ == '__main__':
    main(sys.argv[1:])
