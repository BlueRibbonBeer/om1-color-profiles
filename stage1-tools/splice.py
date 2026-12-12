#!/usr/bin/env python3
"""stage 1: put the assembled hook (build/<name>.hook.bin, build/<name>.code.bin) into a main block, then pack.

    python -I splice.py <main block in> <hook name> <tag>
Checks the hook site's stock bytes and the cave, refuses any other change, packs with cp_pack.py from the cp2 container,
and prints the sha256s.  Outputs <main block>-<tag> in out-fs1 and out-fs1/E1431900-fs1-<tag>.BIN.
"""
import hashlib
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OMS = os.path.dirname(HERE)
B = 0x60021020
HOOK_SITE = 0x603f6932
HOOK_ORIG = bytes.fromhex('dd8b2bffffa00c')
CAVE, CAVE_LEN = 0x6030f05b, 1349
BODY = 0x1ffffc0


def main(argv):
    src, name, tag = argv[0], argv[1], argv[2]
    hook = open(os.path.join(HERE, 'build', name + '.hook.bin'), 'rb').read()
    code = open(os.path.join(HERE, 'build', name + '.code.bin'), 'rb').read()
    img = open(src, 'rb').read()
    if len(img) != BODY:
        raise SystemExit('not a main block')
    if len(hook) != 7 or hook[0] != 0xDD or hook[5:] != HOOK_ORIG[5:]:
        raise SystemExit('the hook is not `call ...,[d2,a2],12`: %s' % hook.hex(' '))
    rel = int.from_bytes(hook[1:5], 'little', signed=True)
    if not (CAVE <= (HOOK_SITE + rel) & 0xFFFFFFFF < CAVE + len(code)):
        raise SystemExit('the hook does not call into the new code')
    if len(code) > CAVE_LEN:
        raise SystemExit('the new code is %d bytes, the cave holds %d' % (len(code), CAVE_LEN))
    o, c = HOOK_SITE - B, CAVE - B
    if img[o:o + 7] != HOOK_ORIG:
        raise SystemExit('the hook site holds %s' % img[o:o + 7].hex(' '))
    if img[c:c + CAVE_LEN] != b'\xff' * CAVE_LEN:
        raise SystemExit('the cave is not all 0xFF')
    new = bytearray(img)
    new[o:o + 7] = hook
    new[c:c + len(code)] = code
    new = bytes(new)
    diff = [i for i, (x, y) in enumerate(zip(img, new)) if x != y]
    if any(not (o <= i < o + 7 or c <= i < c + len(code)) for i in diff):
        raise SystemExit('bytes changed outside the hook site and the cave')
    main_out = os.path.join(OMS, 'out-fs1', 'e14p-%s-main.bin' % tag)
    open(main_out, 'wb').write(new)
    print('main block %s  sha256 %s  (%d bytes differ from its input; new code %d bytes)' % (
        main_out, hashlib.sha256(new).hexdigest(), len(diff), len(code)))
    base = os.path.join(OMS, 'out-fs1', 'E1431900-fs1-cp2.BIN')
    out = os.path.join(OMS, 'out-fs1', 'E1431900-fs1-%s.BIN' % tag)
    r = subprocess.run([sys.executable, '-I', os.path.join(OMS, 'cp_pack.py'), base, main_out, out], cwd=OMS, capture_output=True, text=True)
    sys.stdout.write(r.stdout)
    if r.returncode != 0:
        sys.stderr.write(r.stderr)
        raise SystemExit('packing failed')
    a, b = open(base, 'rb').read(), open(out, 'rb').read()
    outside = [i for i, (x, y) in enumerate(zip(a, b)) if x != y and not (32 <= i < 32 + BODY or 32 + BODY + 28 <= i < 32 + BODY + 32)]
    if len(a) != len(b) or outside:
        raise SystemExit('the container differs outside block 0')
    print('container sha256 %s' % hashlib.sha256(b).hexdigest())


if __name__ == '__main__':
    main(sys.argv[1:])
