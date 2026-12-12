#!/usr/bin/env python3
"""stage 1 (the color-wheel port to E146): build the firmware with the refresh hook.

    python -I build.py a            build A: the hook only
    python -I build.py b            build B: A + the set number / family memory bookkeeping (902, 967, 900, 966)
    python -I build.py a --no-pack  stop after the main block

What it does, refusing at any step whose expectation fails:
  1. generates the per-mode tables from the E146 setting ids, checking every id against the firmware's own names;
  2. assembles and links the hook (stage1-tools/<name>.s + the tables -> build/<name>.s) in WSL;
  3. splices it into the cp2 main block (out-fs1/e14p-cp2-main.bin): the 7-byte call at the hook site and the new
     code in the cave, after checking the stock bytes there; everything else must stay identical;
  4. packs the container with cp_pack.py (the 32-byte headers are never touched) from the cp2 container.
Outputs: out-fs1/e14p-cp3a-main.bin and out-fs1/E1431900-fs1-cp3a.BIN.
"""
import hashlib
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OMS = os.path.dirname(HERE)
BASE = 0x60021020
HOOK_SITE = 0x603f6932                 # the refresh caller's last `call writer,[d2,a2],12` (setting 866)
HOOK_ORIG = bytes.fromhex('dd8b2bffffa00c')
CAVE, CAVE_LEN = 0x6030f05b, 1349      # inside section 1, between two functions
STRIDE = 96                            # bytes per mode table (24 entries of 4 bytes)
BODY = 0x1ffffc0                       # the main block's length
VARIANTS = {'a': ('hook_a', 'cp3a'), 'b': ('hook_b', 'cp3b'), 'c': ('hook_c', 'cp3d'), 'e': ('hook_e', 'cp3e'), 'g': ('hook_g', 'cp3g')}

names = {int(a): b for a, b in (l.split() for l in open(os.path.join(OMS, 'stage0-tools', 'names-e146.tsv')) if len(l.split()) == 2)}

# E146 setting ids (the firmware's own names, stage 0): the first set's ids; a set adds 1 (sharp, contrast, filter, ...), 12 (the colour sectors) or 3 (tone)
CC2 = dict(sharp=903, contrast=906, vivid=921, tone=957)
MC = dict(sharp=968, contrast=971, grain=975, color=978, filter=981, level=985, shading=989, tone=992)
EFF = dict(contrast=8, sharp=7, vivid=909, filter=130, color=131, grain=974, level=984, shading=988)
EFF_NAMES = {'contrast': 'MODE_CONTRAST', 'sharp': 'MODE_SHARP', 'vivid': 'MODE_COLOR_CREATOR_2_VIVID_1', 'filter': 'MODE_MONOTONEFILTER',
             'color': 'MODE_MONOTONECOLOR', 'grain': 'MODE_MONOCHROME_CREATOR_GRANULAR', 'level': 'MODE_MONOCHROME_CREATOR_LEVEL',
             'shading': 'MODE_MONOCHROME_CREATOR_SHADING'}
TONE = (383, 690, 382)                 # effective tone control: high, middle, low -- NOT written in build A (the user's own settings in E146)
TONE_NAMES = ('MODE_TONE_CONTROL_HIGH', 'MODE_TONE_CONTROL_MIDDLE', 'MODE_TONE_CONTROL_LOW')
# the effective settings the stock refresh never writes, with their stock defaults (read on a blank camera, stage 0):
# they are put back to these when the camera leaves the profiles
STOCK_DEFAULT = {**{EFF['vivid'] + k: 0 for k in range(12)}, EFF['grain']: 0, EFF['level']: 2, EFF['shading']: 0}


def named(id_, name):
    got = names.get(id_)
    if got != name:
        raise SystemExit('setting %d is %r in the E146 name table, expected %r' % (id_, got, name))


def tables():
    """six tables (Color Profile 1..3, Monochrome Profile 1..3): lists of (a setting of the set, or 0 = write 0; the effective setting)"""
    for k, v in EFF.items():
        named(v, EFF_NAMES[k])
    for j in range(3):
        named(TONE[j], TONE_NAMES[j])
    out = []
    for n in (1, 2, 3):                                   # Color Profile n: the colour set's values (as OM-3's refresh does)
        s, c, v = CC2['sharp'] + n - 1, CC2['contrast'] + n - 1, CC2['vivid'] + 12 * (n - 1)
        named(s, 'MODE_COLOR_CREATOR_2_SHARP_SET%d' % n)
        named(c, 'MODE_COLOR_CREATOR_2_CONTRAST_SET%d' % n)
        named(v, 'MODE_COLOR_CREATOR_2_VIVID_SET%d_1' % n)
        named(v + 11, 'MODE_COLOR_CREATOR_2_VIVID_SET%d_12' % n)
        e = [(c, EFF['contrast']), (s, EFF['sharp'])]
        e += [(v + k, EFF['vivid'] + k) for k in range(12)]
        out.append(('Color Profile %d' % n, e))
    for n in (1, 2, 3):                                   # Monochrome Profile n
        s, c, g, col, f, lv, sh = (MC['sharp'] + n - 1, MC['contrast'] + n - 1, MC['grain'] + n - 1, MC['color'] + n - 1,
                                    MC['filter'] + n - 1, MC['level'] + n - 1, MC['shading'] + n - 1)
        for i, stem in ((s, 'SHARP'), (c, 'CONTRAST'), (g, 'GRANULAR'), (col, 'MONOTONECOLOR'), (f, 'MONOTONEFILTER'), (lv, 'LEVEL'), (sh, 'SHADING')):
            named(i, 'MODE_MONOCHROME_CREATOR_%s_SET%d' % (stem, n))
        e = [(c, EFF['contrast']), (s, EFF['sharp']), (f, EFF['filter']), (col, EFF['color']), (g, EFF['grain']), (lv, EFF['level']), (sh, EFF['shading'])]
        e += [(0, EFF['vivid'] + k) for k in range(12)]   # the effective colour-sector values are 0 in monochrome
        out.append(('Monochrome Profile %d' % n, e))
    for _, e in out:
        if len(e) + 1 > STRIDE // 4:
            raise SystemExit('a table does not fit its stride')
    return out


def entry(s, eff_id):
    return '        .short  %5d, %5d          /* %s -> %s */' % (s, eff_id, names[s] if s else '0 (write 0)', names[eff_id])


def source(variant):
    src, _ = VARIANTS[variant]
    text = open(os.path.join(HERE, src + '.s'), encoding='utf-8').read()
    if text.count('/* TABLES */') != 1:
        raise SystemExit('the assembly source needs exactly one /* TABLES */ marker')
    lines = ['tbl:']
    tabs = tables()
    for i, (title, e) in enumerate(tabs):
        lines.append('/* %s */' % title)
        lines.append('tbl%d:' % i)
        lines += [entry(s, eff_id) for s, eff_id in e]
        lines.append('        .short  0, 0                    /* end */')
        used = 4 * (len(e) + 1)
        if used < STRIDE:
            lines.append('        .zero   %d' % (STRIDE - used))
        lines.append('')
    lines.append('/* leaving the profiles: the effective settings the stock refresh never writes, back to 0 (level, whose stock default is 2, is written by the code) */')
    lines.append('tbl_reset:')
    lines += [entry(0, i) for i, d in sorted(STOCK_DEFAULT.items()) if d == 0]
    lines.append('        .short  0, 0                    /* end */')
    lines.append('')
    lines.append('/* are they still at their stock defaults? {setting, stock default}, 0 ends */')
    lines.append('chk_tbl:')
    for i, d in sorted(STOCK_DEFAULT.items()):
        lines.append('        .short  %5d, %5d          /* %s: %d */' % (i, d, names[i], d))
    lines.append('        .short  0, 0                    /* end */')
    return text.replace('/* TABLES */', '\n'.join(lines))


def run(cmd, cwd=OMS):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    sys.stdout.write(r.stdout)
    if r.returncode != 0:
        sys.stderr.write(r.stderr)
        raise SystemExit('command failed: %s' % ' '.join(cmd))


def main(argv):
    variant = argv[0]
    src, tag = VARIANTS[variant]
    bdir = os.path.join(HERE, 'build')
    os.makedirs(bdir, exist_ok=True)
    open(os.path.join(bdir, src + '.s'), 'w', encoding='utf-8', newline='\n').write(source(variant))
    if '--asm-only' in argv:
        print('generated', os.path.join(bdir, src + '.s'))
        return
    run(['wsl', '-u', 'root', '--', 'bash', '/mnt/c/Users/Administrator/Desktop/OMS/stage1-tools/asm.sh', src])
    hook = open(os.path.join(bdir, src + '.hook.bin'), 'rb').read()
    code = open(os.path.join(bdir, src + '.code.bin'), 'rb').read()
    if len(hook) != 7:
        raise SystemExit('the hook instruction is %d bytes, expected 7' % len(hook))
    if len(code) > CAVE_LEN:
        raise SystemExit('the new code is %d bytes, the cave holds %d' % (len(code), CAVE_LEN))
    if hook[0] != 0xDD or hook[5:] != HOOK_ORIG[5:]:
        raise SystemExit('the hook is not `call ...,[d2,a2],12`: %s' % hook.hex(' '))
    rel = int.from_bytes(hook[1:5], 'little', signed=True)
    target = (HOOK_SITE + rel) & 0xFFFFFFFF
    if not (CAVE <= target < CAVE + len(code)):
        raise SystemExit('the hook calls 0x%x, expected inside the new code at 0x%x + %d' % (target, CAVE, len(code)))
    cp2_path = os.path.join(OMS, 'out-fs1', 'e14p-cp2-main.bin')
    cp2 = open(cp2_path, 'rb').read()
    if len(cp2) != BODY or hashlib.sha256(cp2).hexdigest()[:8] != 'f528ef72':
        raise SystemExit('the cp2 main block is not the expected file')
    o, c = HOOK_SITE - BASE, CAVE - BASE
    if cp2[o:o + 7] != HOOK_ORIG:
        raise SystemExit('the hook site holds %s, expected the stock call %s' % (cp2[o:o + 7].hex(' '), HOOK_ORIG.hex(' ')))
    if cp2[c:c + CAVE_LEN] != b'\xff' * CAVE_LEN:
        raise SystemExit('the cave is not all 0xFF in the cp2 main block')
    new = bytearray(cp2)
    new[o:o + 7] = hook
    new[c:c + len(code)] = code
    new = bytes(new)
    diff = [i for i, (x, y) in enumerate(zip(cp2, new)) if x != y]
    inside = [i for i in diff if o <= i < o + 7 or c <= i < c + len(code)]
    if len(inside) != len(diff) or len(new) != len(cp2):
        raise SystemExit('bytes changed outside the hook site and the cave')
    main_out = os.path.join(OMS, 'out-fs1', 'e14p-%s-main.bin' % tag)
    open(main_out, 'wb').write(new)
    print('main block: %s' % main_out)
    print('  sha256 %s' % hashlib.sha256(new).hexdigest())
    print('  %d bytes differ from cp2: %d at the hook site, %d in the cave (new code %d bytes at 0x%x, the cave holds %d)' % (
        len(diff), sum(1 for i in diff if o <= i < o + 7), sum(1 for i in diff if c <= i < c + len(code)), len(code), CAVE, CAVE_LEN))
    if '--no-pack' in argv:
        return
    base = os.path.join(OMS, 'out-fs1', 'E1431900-fs1-cp2.BIN')
    out = os.path.join(OMS, 'out-fs1', 'E1431900-fs1-%s.BIN' % tag)
    run([sys.executable, '-I', os.path.join(OMS, 'cp_pack.py'), base, main_out, out])
    a, b = open(base, 'rb').read(), open(out, 'rb').read()
    if len(a) != len(b):
        raise SystemExit('the container length changed')
    outside = [i for i, (x, y) in enumerate(zip(a, b)) if x != y and not (32 <= i < 32 + BODY or 32 + BODY + 28 <= i < 32 + BODY + 32)]
    if outside:
        raise SystemExit('the container differs from cp2 outside block 0\'s body and checksum word, first at %d' % outside[0])
    print('container vs cp2: differences only in block 0\'s body and its checksum word (%d file bytes); file sha256 %s' % (
        sum(1 for x, y in zip(a, b) if x != y), hashlib.sha256(b).hexdigest()))


if __name__ == '__main__':
    main(sys.argv[1:])
