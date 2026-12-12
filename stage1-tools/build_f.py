#!/usr/bin/env python3
"""stage 1, build F: the set number goes into the picture-mode RECORD (data only) instead of being written by the hook.

The record words of setting 111 map to the group's settings in order: word0 -> 111, word1 -> 1710, word2 -> 361,
word3 -> 902 (COLOR_CREATOR_2_SELECT), word4 -> 967 (MONOCHROME_CREATOR_SELECT).  So a mode can carry its set number
the same way an ART mode carries its type -- the stock record mechanism, no hook writes to those settings (builds B and E
did that from the hook and the refresh re-entered in a loop).

  row 39 (value 54, Color Profile 1)      {54,0,0,0} -> {54,0,0,1,0}
  row 40 (value 55, Color Profile 2)      {55,0,0,0} -> {55,0,0,2,0}
  row 41 (value 56, Color Profile 3)      {56,0,0,0} -> {56,0,0,3,0}
  row 42 (value 57, Monochrome Profile 1)  {57,0,0,0} -> {57,0,0,0,1}
  row 43 (value 58, Monochrome Profile 2)  {58,0,0,0} -> {58,0,0,0,2}
  row 44 (value 59, Monochrome Profile 3)  {59,0,0,0} -> {59,0,0,0,3}
The values 54..59 (which the GUI shows and the hook keys on) are unchanged.  The hook is build A's.

    python -I build_f.py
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
        (42, (57, 0, 0, 0, 1)), (43, (58, 0, 0, 0, 2)), (44, (59, 0, 0, 0, 3))]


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
        if v != new[0] or tuple(cur[:4]) != (new[0], 0, 0, 0) or cur[4] != 0:
            raise SystemExit('row %d: value %d, record %s; expected value %d and record {%d,0,0,0,0}' % (i, v, cur, new[0], new[0]))
        struct.pack_into('<5I', out, at - B, *new)
        print('row %2d (value %d): record %s -> %s' % (i, v, cur[:4], new))
    staged = os.path.join(OMS, 'out-fs1', 'e14p-cp3f-data.bin')
    open(staged, 'wb').write(out)
    print('data-edited main block: %s (sha256 %s)' % (staged, hashlib.sha256(out).hexdigest()[:16]))
    sys.path.insert(0, HERE)
    import build
    gen = os.path.join(HERE, 'build', 'hook_a.s')
    with open(gen, 'w', encoding='utf-8', newline='\n') as f:
        f.write(build.source('a'))
    run(['wsl', '-u', 'root', '--', 'bash', '/mnt/c/Users/Administrator/Desktop/OMS/stage1-tools/asm.sh', 'hook_a'])
    run([sys.executable, '-I', os.path.join(HERE, 'splice.py'), staged, 'hook_a', 'cp3f'])


if __name__ == '__main__':
    main(sys.argv[1:])
