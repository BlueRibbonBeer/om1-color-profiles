#!/usr/bin/env python3
"""stage 4 CPU wheel, probe C3: H3 + a hook at the page's first draw (0x610ea133) that draws a test pattern with the
stock rectangle API after the stock call.  See code_c1.s.  Simulator only.
    python -I build_c3.py            -> out-fs1/e14p-c1-main.bin (+ /root/fw/e14p-c1-main.bin)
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
CODE_CAVE, CODE_END = 0x6030fa02, 0x6030fda0
SITE, SITE_ORIG = 0x610eb01e, bytes.fromhex('dd 35 92 a2 ff e0 3c')
BACK = 0x610eb025
NAME = 'c3'


def main():
    img = bytearray(open(SRC, 'rb').read())
    if hashlib.sha256(img).hexdigest() != SRC_SHA:
        raise SystemExit('not the H3 main block')
    old = bytes(img)

    def rd(a, n):
        return bytes(img[a - B:a - B + n])

    if rd(CODE_CAVE, CODE_END - CODE_CAVE) != b'\xff' * (CODE_END - CODE_CAVE):
        raise SystemExit('the code cave is not free')
    os.makedirs(os.path.join(HERE, 'build'), exist_ok=True)
    ld = os.path.join(HERE, 'build', 'code_%s.gen.ld' % NAME)
    open(ld, 'w', encoding='utf-8', newline=chr(10)).write(chr(10).join([
        'SECTIONS { .text 0x%08x : { *(.text) } }' % CODE_CAVE,
        'wrap = 0x60b14253;', 'back = 0x%08x;' % BACK, 'tblp = 0x62c80000;', 'tbllo = 0x62c80010;', 'tblhi = 0x62c81000;',
        'ctype = 0x61344230;', '']))
    r = subprocess.run(['wsl', '-u', 'root', '--', 'bash', '/mnt/c/Users/Administrator/Desktop/OMS/stage2-tools/asm_s2.sh',
                        'code_' + NAME], capture_output=True, text=True, encoding='utf-8', errors='replace')
    sys.stdout.write(r.stdout)
    if r.returncode != 0:
        sys.stderr.write(r.stderr)
        raise SystemExit('assembling the new code failed')
    code = open(os.path.join(HERE, 'build', 'code_%s.bin' % NAME), 'rb').read()
    if len(code) > CODE_END - CODE_CAVE:
        raise SystemExit('the hook is %d bytes, the cave holds %d' % (len(code), CODE_END - CODE_CAVE))
    img[CODE_CAVE - B:CODE_CAVE - B + len(code)] = code
    if rd(SITE, len(SITE_ORIG)) != SITE_ORIG:
        raise SystemExit('the hook site does not hold the expected bytes')
    img[SITE - B:SITE - B + 5] = bytes([0xDC]) + struct.pack('<i', CODE_CAVE - SITE)
    img[SITE - B + 5:SITE - B + 7] = bytes([0xCB, 0xCB])
    new = bytes(img)
    diff = [i for i, (x, y) in enumerate(zip(old, new)) if x != y]
    allowed = [(CODE_CAVE - B, CODE_CAVE - B + len(code)), (SITE - B, SITE - B + 7)]
    stray = [i for i in diff if not any(lo <= i < hi for lo, hi in allowed)]
    if stray:
        raise SystemExit('%d bytes changed outside the hook and the site (first at 0x%x)' % (len(stray), stray[0] + B))
    out = os.path.join(OMS, 'out-fs1', 'e14p-%s-main.bin' % NAME)
    open(out, 'wb').write(new)
    print('hook %d bytes at 0x%08x; site 0x%08x -> jmp' % (len(code), CODE_CAVE, SITE))
    print('main block %s  sha256 %s  (%d bytes differ from H3)' % (out, hashlib.sha256(new).hexdigest(), len(diff)))
    subprocess.run(['wsl', '-u', 'root', '--', 'bash', '-c',
                    'cp /mnt/c/Users/Administrator/Desktop/OMS/out-fs1/e14p-%s-main.bin /root/fw/e14p-%s-main.bin' % (NAME, NAME)], check=True)


if __name__ == '__main__':
    main()
