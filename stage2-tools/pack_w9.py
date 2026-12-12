#!/usr/bin/env python3
"""stage 2, build H3: put the new main block into the flashable container and prove what came out
(H2 plus six allowed-value arrays reversed; see build_h3.py).

    python -I pack_h2.py [tag]        (default tag: h2)

  base container : out-fs1/E1431900-fs1-<base>.BIN   (default base: cp3g, the one on the camera now)
  main block     : out-fs1/e14p-<tag>-main.bin
  output         : out-fs1/E1431900-fs1-<tag>.BIN    (flash it renamed to E1439999.BIN)

Checks, all of which stop the script: the container walks to its end; every block's checksum is right; the six
32-byte headers are byte-identical to the base's; blocks 1..5 are byte-identical to the base's; block 0 decoded
equals the main block; the main block differs from cp3g's only inside the two caves, the fifteen immediates and
the six allowed-value arrays (0x605fc548, 0x605fc55c, 0x605fc552, 0x605fc566, 0x605fc380, 0x605fc377), and the W9 hook, its latch and its hook site.
"""
import hashlib
import os
import struct
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OMS = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(OMS, 'om-emu', 'tools'))
import olyfw

B = 0x60021020
BODY = 0x1ffffc0


def sha(b):
    return hashlib.sha256(b).hexdigest()


def main(argv):
    tag = argv[0] if argv else 'h3'
    base_tag = argv[1] if len(argv) > 1 else 'cp3g'
    base = os.path.join(OMS, 'out-fs1', 'E1431900-fs1-%s.BIN' % base_tag)
    mainbin = os.path.join(OMS, 'out-fs1', 'e14p-%s-main.bin' % tag)
    out = os.path.join(OMS, 'out-fs1', 'E1431900-fs1-%s.BIN' % tag)
    mb = open(mainbin, 'rb').read()
    if len(mb) != BODY:
        raise SystemExit('the main block has the wrong length')
    # the main block against cp3g's: only the caves and the immediates may differ
    cp3g = open(os.path.join(OMS, 'out-fs1', 'e14p-cp3g-main.bin'), 'rb').read()
    diff = [i for i, (x, y) in enumerate(zip(cp3g, mb)) if x != y]
    sites = [0x611ae228, 0x611ae22f, 0x611b381a, 0x611b382c, 0x611b387c, 0x611b388e, 0x611b3a04, 0x611b3a16, 0x611b3a66, 0x611b3a78,
             0x611a282d, 0x611a2843, 0x611a2874, 0x611a28d5, 0x603e7f33]
    sizes = [2, 4, 4, 1, 4, 1, 4, 1, 4, 1, 4, 2, 4, 2, 6]
    arrays = ((0x605fc548, 2, 5), (0x605fc55c, 2, 5), (0x605fc552, 2, 5), (0x605fc566, 2, 5), (0x605fc380, 1, 5), (0x605fc377, 1, 9))
    allowed = [(0x603106e0 - B, 0x603106e0 - B + 1300), (0x6030f3f0 - B, 0x6030f3f0 - B + 142),
               (0x6030f480 - B, 0x6030f4e6 - B),                      # the W9 hook
               (0x60310bf4 - B, 0x60310bfc - B),                      # the W9 latch
               (0x611a2642 - B, 0x611a2649 - B)]                      # the W9 hook site
    allowed += [(a - B, a - B + n) for a, n in zip(sites, sizes)]
    allowed += [(a - B, a - B + n * e) for a, e, n in arrays]
    stray = [i for i in diff if not any(lo <= i < hi for lo, hi in allowed)]
    if stray:
        raise SystemExit('%d bytes of the main block differ from cp3g outside the caves, the immediates and the six arrays (first at 0x%x)' % (
            len(stray), stray[0] + B))
    print('main block %s  sha256 %s  (%d bytes differ from cp3g, inside the two caves, the fifteen immediates and the six allowed arrays)' % (
        mainbin, sha(mb), len(diff)))
    r = subprocess.run([sys.executable, '-I', os.path.join(OMS, 'cp_pack.py'), base, mainbin, out], cwd=OMS,
                       capture_output=True, text=True)
    sys.stdout.write(r.stdout)
    if r.returncode != 0:
        sys.stderr.write(r.stderr)
        raise SystemExit('packing failed')
    # prove it again from the file
    a, b = open(base, 'rb').read(), open(out, 'rb').read()
    if len(a) != len(b):
        raise SystemExit('the output has another length than the base')
    ba, ea = olyfw.walk(a)
    bb, eb = olyfw.walk(b)
    if eb != len(b) or len(ba) != len(bb):
        raise SystemExit('the output does not walk like the base')
    for (oa, ha, _), (ob, hb, db) in zip(ba, bb):
        if a[oa:oa + 32] != b[ob:ob + 32]:
            raise SystemExit('a block header changed at 0x%x' % oa)
        if not hb.get('cksum_ok'):
            raise SystemExit('a block of the output fails its checksum at 0x%x' % ob)
    for (oa, ha, da), (ob, hb, db) in list(zip(ba, bb))[1:]:
        if a[oa:oa + 32 + ha['len'] + 32] != b[ob:ob + 32 + hb['len'] + 32]:
            raise SystemExit('a block other than block 0 changed at 0x%x' % ob)
    if bb[0][2] != mb:
        raise SystemExit('block 0 of the output does not decode to the main block')
    if b[:32] != a[:32]:
        raise SystemExit('block 0\'s header changed')
    print('container %s' % out)
    print('   size %d, %d blocks, every checksum ok, the six 32-byte headers and blocks 1..5 identical to %s' % (len(b), len(bb), base_tag))
    print('   sha256 %s' % sha(b))


if __name__ == '__main__':
    main(sys.argv[1:])
