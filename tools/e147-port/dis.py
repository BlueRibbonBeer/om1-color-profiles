#!/usr/bin/env python3
"""Disassemble a slice of a decoded block in WSL /root/p3 and print it (hex immediates).

    python -I dis.py <tag> <runtime addr> <len> [--noaddr]
tag: port | e146 | e147 | e143 (main blocks) or e146_blk3 ... (block 3s; addresses are raw offsets)
"""
import argparse
import re
import subprocess
import sys
from pathlib import Path

WSL_SCRIPT = '/mnt/c/Users/Administrator/Desktop/OMS/e147port-tools/wsl_dis.sh'
LINE = re.compile(r'^\s*([0-9a-f]+):\s+((?:[0-9a-f]{2}\s)*)(.*)$')
DEC = re.compile(r'^(-?\d+),(d[0-3]|a[0-3])$')


def dis(tag, addr, n):
    cmd = ['wsl', '-u', 'root', '--', 'bash', WSL_SCRIPT, tag, hex(addr), hex(n)]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace')
    out = []
    for ln in r.stdout.splitlines():
        m = LINE.match(ln)
        if not m:
            if ln.strip():
                out.append((None, '', ln.strip()))
            continue
        parts = re.sub(r'\s+', ' ', m.group(3).strip()).split(' ', 1)
        text = parts[0]
        if len(parts) > 1:
            mm = DEC.match(parts[1])
            text += ' ' + (f'{int(mm.group(1)) & 0xFFFFFFFF:#010x},{mm.group(2)}' if mm else parts[1])
        out.append((int(m.group(1), 16), m.group(2).replace(' ', ''), text))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('tag')
    ap.add_argument('addr', type=lambda x: int(x, 0))
    ap.add_argument('len', type=lambda x: int(x, 0))
    ap.add_argument('--noaddr', action='store_true')
    a = ap.parse_args()
    for addr, bs, text in dis(a.tag, a.addr, a.len):
        if addr is None:
            print(text)
            continue
        # strings referenced as immediates are not resolved here; keep the line compact
        print(f'{addr:#010x}  {bs:<14s} {text}' if not a.noaddr else f'{bs:<14s} {text}')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
