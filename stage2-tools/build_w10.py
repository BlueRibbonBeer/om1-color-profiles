#!/usr/bin/env python3
"""stage 4 probe W8: H3 + a hook that starts the COLOR_CREATOR2 (12-zone) wheel once per Color Profile page visit.

See code_w10.s for the reasoning.  Hook site 0x611a2780 (the row-refresh dispatcher): its first seven bytes
`mov d0,d2 ; mov d1,d3 ; call 0x6118b805` become `jmp hook ; nop ; nop`; the hook re-runs them, then (on 111 = 54..56,
once per visit) calls the various-draw module's start with type 2, and jumps back to 0x611a2786.  The latch byte lives
at 0x60310bf4 in the data cave.

    python -I build_w8.py            -> out-fs1/e14p-w10-main.bin (+ /root/fw/e14p-w10-main.bin)
"""
import hashlib
import os
import struct
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OMS = os.path.dirname(HERE)
B = 0x60021020
SRC = os.path.join(OMS, 'out-fs1', 'e14p-h3-main.bin')
SRC_SHA = '2f47ec7ee9af805aad6ef9dcc5f78d4c1a2ab73452aef1d2e20f7bd6be7e9705'
CODE_CAVE, CODE_END = 0x6030f480, 0x6030f5a0
LATCH = 0x60310bf4
SITE, SITE_ORIG = 0x611a2642, bytes.fromhex('82 87 dd c1 91 fe ff')
BACK = 0x611a264b


def main():
    img = bytearray(open(SRC, 'rb').read())
    if hashlib.sha256(img).hexdigest() != SRC_SHA:
        raise SystemExit('not the H3 main block')
    old = bytes(img)

    def rd(a, n):
        return bytes(img[a - B:a - B + n])

    if rd(CODE_CAVE, CODE_END - CODE_CAVE) != b'\xff' * (CODE_END - CODE_CAVE):
        raise SystemExit('the code cave is not free')
    if rd(LATCH, 8) != b'\xff' * 8:
        raise SystemExit('the latch place is not free')
    img[LATCH - B:LATCH - B + 8] = b'\0' * 8

    os.makedirs(os.path.join(HERE, 'build'), exist_ok=True)
    ld = os.path.join(HERE, 'build', 'code_w10.gen.ld')
    open(ld, 'w', encoding='utf-8', newline=chr(10)).write(chr(10).join([
        'SECTIONS { .text 0x%08x : { *(.text) } }' % CODE_CAVE,
        'inner = 0x603e75f1;', 'latch = 0x%08x;' % LATCH, 'modget = 0x60b6ab6d;', 'start = 0x60b122dc;',
        'back = 0x%08x;' % BACK, 'alloc = 0x6118b805;', '']))
    r = subprocess.run(['wsl', '-u', 'root', '--', 'bash', '/mnt/c/Users/Administrator/Desktop/OMS/stage2-tools/asm_s2.sh',
                        'code_w10'], capture_output=True, text=True, encoding='utf-8', errors='replace')
    sys.stdout.write(r.stdout)
    if r.returncode != 0:
        sys.stderr.write(r.stderr)
        raise SystemExit('assembling the new code failed')
    code = open(os.path.join(HERE, 'build', 'code_w10.bin'), 'rb').read()
    if len(code) > CODE_END - CODE_CAVE:
        raise SystemExit('the hook is %d bytes, the cave holds %d' % (len(code), CODE_END - CODE_CAVE))
    img[CODE_CAVE - B:CODE_CAVE - B + len(code)] = code
    if rd(SITE, len(SITE_ORIG)) != SITE_ORIG:
        raise SystemExit('the hook site does not hold the expected bytes')
    img[SITE - B:SITE - B + 5] = bytes([0xDC]) + struct.pack('<i', CODE_CAVE - SITE)   # disp is added to the jmp's own address (verified on gas output)
    img[SITE - B + 5:SITE - B + 7] = bytes([0xCB, 0xCB])                                          # nop x2
    new = bytes(img)
    diff = [i for i, (x, y) in enumerate(zip(old, new)) if x != y]
    allowed = [(CODE_CAVE - B, CODE_CAVE - B + len(code)), (LATCH - B, LATCH - B + 8), (SITE - B, SITE - B + 7)]
    stray = [i for i in diff if not any(lo <= i < hi for lo, hi in allowed)]
    if stray:
        raise SystemExit('%d bytes changed outside the hook, the code cave and the latch (first at 0x%x)' % (len(stray), stray[0] + B))
    out = os.path.join(OMS, 'out-fs1', 'e14p-w10-main.bin')
    open(out, 'wb').write(new)
    print('hook %d bytes at 0x%08x; site 0x%08x -> jmp; latch 0x%08x' % (len(code), CODE_CAVE, SITE, LATCH))
    print('main block %s  sha256 %s  (%d bytes differ from H3)' % (out, hashlib.sha256(new).hexdigest(), len(diff)))
    subprocess.run(['wsl', '-u', 'root', '--', 'bash', '-c',
                    'cp /mnt/c/Users/Administrator/Desktop/OMS/out-fs1/e14p-w10-main.bin /root/fw/e14p-w10-main.bin'], check=True)


if __name__ == '__main__':
    main()
