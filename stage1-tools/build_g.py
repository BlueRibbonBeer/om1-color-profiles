#!/usr/bin/env python3
"""stage 1, build G: the three Monochrome Profiles all use E146's Monotone raw mode (5) and carry their set number in
the record (word4 -> 967); the hook picks the set from 967 and leaves the stock Monochrome (967 = 0) alone.

Data edits on out-fs1/e14p-cp2-main.bin (record array 0x605ef0e8, value table 0x605e7274):
  row 39/40/41 (54/55/56, Color Profiles): {54,0,0,1,0} / {55,0,0,2,0} / {56,0,0,3,0}   (build F's)
  row 42/43/44 (57/58/59, Monochrome Profiles): {5,0,0,0,1} / {5,0,0,0,2} / {5,0,0,0,3}
    python -I build_g.py
"""
import hashlib
import os
import struct
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OMS = os.path.dirname(HERE)
B = 0x60021020
REC, VAL = 0x605ef0e8, 0x605e7274
SRC = os.path.join(OMS, 'out-fs1', 'e14p-cp2-main.bin')
PLAN = [(39, (54, 0, 0, 1, 0)), (40, (55, 0, 0, 2, 0)), (41, (56, 0, 0, 3, 0)),
        (42, (5, 0, 0, 0, 1)), (43, (5, 0, 0, 0, 2)), (44, (5, 0, 0, 0, 3))]


def run(cmd):
    r = subprocess.run(cmd, cwd=OMS, capture_output=True, text=True)
    sys.stdout.write(r.stdout)
    if r.returncode != 0:
        sys.stderr.write(r.stderr)
        raise SystemExit('command failed: %s' % ' '.join(cmd))


def main(argv):
    raw = open(SRC, 'rb').read()
    if hashlib.sha256(raw).hexdigest()[:8] != 'f528ef72':
        raise SystemExit('not the cp2 main block')
    out = bytearray(raw)
    for i, new in PLAN:
        at = REC + 64 * i
        v = struct.unpack_from('<I', raw, VAL - B + 4 * i)[0]
        cur = struct.unpack_from('<5I', raw, at - B)
        want_old = (v, 0, 0, 0, 0)
        if tuple(cur) != want_old:
            raise SystemExit('row %d: value %d, record %s; expected %s' % (i, v, cur, want_old))
        struct.pack_into('<5I', out, at - B, *new)
        print('row %2d (value %d): record %s -> %s' % (i, v, cur, new))
    staged = os.path.join(OMS, 'out-fs1', 'e14p-cp3g-data.bin')
    open(staged, 'wb').write(out)
    print('data-edited main block: %s (sha256 %s)' % (staged, hashlib.sha256(out).hexdigest()[:16]))
    sys.path.insert(0, HERE)
    import build
    with open(os.path.join(HERE, 'build', 'hook_g.s'), 'w', encoding='utf-8', newline='\n') as f:
        f.write(build.source('g'))
    run(['wsl', '-u', 'root', '--', 'bash', '/mnt/c/Users/Administrator/Desktop/OMS/stage1-tools/asm.sh', 'hook_g'])
    run([sys.executable, '-I', os.path.join(HERE, 'splice.py'), staged, 'hook_g', 'cp3g'])


if __name__ == '__main__':
    main(sys.argv[1:])
