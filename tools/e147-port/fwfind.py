#!/usr/bin/env python3
"""Find byte patterns in decoded blocks and (optionally) disassemble around the hits.

    python -I fwfind.py IMAGE BIN [--base 0x60021020] [--ctx 48] [--dis] [--max 20]
    python -I fwfind.py IMAGE --str TEXT            (ASCII, case-sensitive)
    python -I fwfind.py IMAGE --ustr TEXT           (UTF-16LE)
    python -I fwfind.py IMAGE --u32 V [--mask M]    (little-endian 32-bit words)

BIN: hex bytes, '?' allowed as a single wildcard nibble pair (use '??' for one byte).
Prints file offset and runtime address of each hit.
"""
import argparse
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = 0x60021020


def pattern(binpat):
    """hex byte string -> regex over bytes ('??' is one wildcard byte)"""
    parts = binpat.split()
    out = b''
    for p in parts:
        out += b'.' if p == '??' else re.escape(bytes([int(p, 16)]))
    return re.compile(out, re.S)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('image')
    ap.add_argument('bin', nargs='?')
    ap.add_argument('--base', default=hex(BASE))
    ap.add_argument('--ctx', type=int, default=48)
    ap.add_argument('--dis', action='store_true')
    ap.add_argument('--max', type=int, default=20)
    ap.add_argument('--str', dest='s')
    ap.add_argument('--ustr', dest='u')
    ap.add_argument('--u32', type=lambda x: int(x, 0))
    ap.add_argument('--mask', type=lambda x: int(x, 0), default=0xFFFFFFFF)
    args = ap.parse_args()
    data = Path(args.image).read_bytes()
    base = int(args.base, 0)
    tag = Path(args.image).stem.split('_')[0]
    needle = None
    if args.s is not None:
        needle = args.s.encode()
    elif args.u is not None:
        needle = args.u.encode('utf-16-le')
    elif args.u32 is not None:
        import numpy as np
        w = np.frombuffer(data[:len(data) // 4 * 4], dtype='<u4')
        idx = np.flatnonzero((w & args.mask) == args.u32)
        print(f'{len(idx)} hit(s)')
        for i in idx[:args.max]:
            off = int(i) * 4
            print(f'  @{off:#010x} rt {base + off:#010x}')
        return
    else:
        p = pattern(args.bin)
    if needle is not None:
        hits, i = [], 0
        while True:
            i = data.find(needle, i)
            if i < 0:
                break
            hits.append(i)
            i += 1
    else:
        hits = [m.start() for m in p.finditer(data)]
    print(f'{len(hits)} hit(s) in {args.image}')
    for off in hits[:args.max]:
        print(f'  @{off:#010x} rt {base + off:#010x}')
    if args.dis and hits:
        cmd = ['wsl', '-u', 'root', '--', 'bash', str(HERE / 'wsl_dis.sh').replace('\\', '/')]
        # WSL path of this script
        cmd[4] = '/mnt/c/Users/Administrator/Desktop/OMS/e147port-tools/wsl_dis.sh'
        cmd += [tag]
        for off in hits[:args.max]:
            cmd += [hex(base + off - args.ctx), hex(2 * args.ctx + 16)]
        r = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace')
        print(r.stdout)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
