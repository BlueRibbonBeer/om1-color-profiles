#!/usr/bin/env python3
"""stage 4, build W2: W1 plus one hook -- the classic Color Creator's editor no longer switches the camera to the Color
Creator mode when its wheel row is entered inside a Color Profile.

Found in the simulator with W1: one detent on the wheel row in Color Profile 1 wrote setting 111 = 21 (the page fell back
to the classic Color Creator's) and then the hue 615.  The write is in the editor's enter handler at 0x6121248c, which
ends with (0x612124ad):
    call 0x60b7b75f,[],4 ; mov (a0),a2 ; mov 111,d0 ; mov (4,a2),a2 ; clr d1 ; mov 21,a1 ; calls (a2) ; clr d0 ; ret
i.e. settings->write(111, 0, 21), unconditional unless 0x612851d8() returned 5.  The nine bytes `call ; mov (a0),a2`
become `jmp wheel_enter ; nop x4` (code_w2.s): the hook reads setting 111 the way the stock callback 0x603f33bf does,
and when the value is 54..56 takes the handler's own exit (0x612124c0) instead of the write.

    python -I build_w2.py            -> out-fs1/e14p-w2-main.bin (+ /root/fw/e14p-w2-main.bin)
"""
import hashlib
import os
import re
import struct
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OMS = os.path.dirname(HERE)
B = 0x60021020
SRC = os.path.join(OMS, 'out-fs1', 'e14p-w1-main.bin')
SRC_SHA = '6f990fefcaa699e8770f173157d610b46cda7f763c66960f66da1f838db52bd9'
CODE_CAVE, CODE_END = 0x6030f480, 0x6030f5a0       # after the stage-2 code and its id list (which end at 0x6030f47e)
SITE, SITE_ORIG = 0x612124ad, bytes.fromhex('dd b2 92 96 ff 00 04 f0 08')
WE_REST, WE_OUT = 0x612124b6, 0x612124c0


def main():
    img = bytearray(open(SRC, 'rb').read())
    if hashlib.sha256(img).hexdigest() != SRC_SHA:
        raise SystemExit('not the W1 main block')
    if img[CODE_CAVE - B:CODE_END - B] != b'\xff' * (CODE_END - CODE_CAVE):
        raise SystemExit('the code cave from 0x%08x is not free' % CODE_CAVE)

    os.makedirs(os.path.join(HERE, 'build'), exist_ok=True)
    ld = os.path.join(HERE, 'build', 'code_w2.gen.ld')
    NL = chr(10)
    open(ld, 'w', encoding='utf-8', newline=NL).write(NL.join([
        'SECTIONS { .text 0x%08x : { *(.text) } }' % CODE_CAVE,
        'inner = 0x603e75f1;',
        'mgr = 0x60b7b75f;',
        'we_rest = 0x%08x;' % WE_REST,
        'we_out = 0x%08x;' % WE_OUT, '']))
    r = subprocess.run(['wsl', '-u', 'root', '--', 'bash', '/mnt/c/Users/Administrator/Desktop/OMS/stage2-tools/asm_s2.sh',
                        'code_w2'], capture_output=True, text=True, encoding='utf-8', errors='replace')
    sys.stdout.write(r.stdout)
    if r.returncode != 0:
        sys.stderr.write(r.stderr)
        raise SystemExit('assembling the new code failed')
    code = open(os.path.join(HERE, 'build', 'code_w2.bin'), 'rb').read()
    if len(code) > CODE_END - CODE_CAVE:
        raise SystemExit('the new code is %d bytes, the cave holds %d' % (len(code), CODE_END - CODE_CAVE))

    def poke(addr, old, rep):
        o = addr - B
        if bytes(img[o:o + len(old)]) != old:
            raise SystemExit('0x%08x holds %s, expected %s' % (addr, bytes(img[o:o + len(old)]).hex(' '), old.hex(' ')))
        img[o:o + len(rep)] = rep

    img[CODE_CAVE - B:CODE_CAVE - B + len(code)] = code
    poke(SITE, SITE_ORIG, bytes([0xCA]) + struct.pack('<I', CODE_CAVE) + bytes([0xCB]) * 4)
    new = bytes(img)
    diff = [i for i, (x, y) in enumerate(zip(open(SRC, 'rb').read(), new)) if x != y]
    allowed = [(CODE_CAVE - B, CODE_CAVE - B + len(code)), (SITE - B, SITE - B + len(SITE_ORIG))]
    if any(not any(lo <= i < hi for lo, hi in allowed) for i in diff):
        raise SystemExit('bytes changed outside the code cave and the hook site')
    out = os.path.join(OMS, 'out-fs1', 'e14p-w2-main.bin')
    open(out, 'wb').write(new)
    print('main block %s  sha256 %s  (%d bytes differ from W1)' % (out, hashlib.sha256(new).hexdigest(), len(diff)))
    subprocess.run(['wsl', '-u', 'root', '--', 'bash', '-c',
                    'cp /mnt/c/Users/Administrator/Desktop/OMS/out-fs1/e14p-w2-main.bin /root/fw/e14p-w2-main.bin'], check=True)


if __name__ == '__main__':
    main()
