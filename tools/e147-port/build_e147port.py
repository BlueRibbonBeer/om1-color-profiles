#!/usr/bin/env python3
"""Build the OM-3 (E147 v1.1) firmware repackaged for the OM-1 (E143) body.

    python -I build_e147port.py --stock E147.BIN --out OUT.BIN [--reference PORT.BIN] [--no-fs1]
                                [--blk3 port[:FILE]|stock|e143[:FILE]] [--blk5 e143[:FILE]|stock]

The recipe is the one the working E146->E143 port (OM1-2-PORT-VERSION.BIN) uses, applied to
the OM-3 build. Every change is listed in PATCHES with the bytes stock E147 v1.1 must have
there; any mismatch stops the build before anything is written.

Container: the heads and tails of all six blocks are those of the reference port, byte for byte (model 0x1430
everywhere, main block version 0x1900), since that is the file the OM-1 is known to accept; the OM-1 refused a
file whose head version had been altered. Bodies are changed only where PATCHES says (main block) or where a
block is taken from another file (--blk3 / --blk5); changed bodies are re-scrambled and the tail checksum
recomputed; untouched blocks are copied byte for byte.

--blk3 / --blk5 choose what goes into the updater/startup block (010e) and the SCPU block (0107):
    blk3: port[:FILE]  the E146->E143 port's block (default): E146's startup/updater with its 962-byte patch.
                       That patch turns the settings-area layout constants from the OM-1 II / OM-3
                       generation's (0x50c, 1300, 0x4003f668 ...) into the OM-1's (0x410, 1048,
                       0x4003f56c ..., the values OM-1 v1.9's own block uses); OM-3's stock block has
                       the same later-generation constants E146's had. The main firmware makes no call
                       into this block's address range in any of the three builds.
          stock       OM-3's own block with its own head, only the model field set to 1430
          e143[:FILE] OM-1 v1.9's own block
    blk5: e143[:FILE]  the OM-1's SCPU image (default): byte-identical in OM-1 v1.9, OM-1 II v1.3 and the
                       reference port, so it is the image every OM-1 runs; OM-3's file carries another one
          stock       OM-3's own SCPU image with its own head, only the model field set to 1430
A block taken from another file must load at the same address and have the same length as the slot
it fills, and its head must be the reference port's (the SCPU block's head carries a content tag in
bytes 0x16..0x1b). Neither block is run by om-emu, so nothing here is tested.
"""
import argparse
import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'om-emu' / 'tools'))
import olyfw  # noqa: E402

STOCK_E147_SHA256 = '8c133084414533159f587bf46bfb4152714c4074312a47c8d8503e33d605696d'
BASE = 0x60021020          # runtime address = main-block offset + BASE
MODEL_OM1 = bytes.fromhex('1430')
VERSION = 0x1900
REFERENCE_PORT_SHA256 = '61e20d1bff0fdead9a201fb7b8ee64af2c01c6adab01984c64ae5710181b0884'


def site(addr, old, new, note):
    return (addr, bytes.fromhex(old) if isinstance(old, str) else old,
            bytes.fromhex(new) if isinstance(new, str) else new, note)


def s(text):
    return text.encode('latin-1')


# ---- identity: the body is an OM-1 ---------------------------------------------------------------------------
NAME_SITES = [
    site(0x60095aa4, s('OM-3'), s('OM-1'), 'name table 1: body name'),
    site(0x600a7338, s('OM-3').replace(b'-\x03', b'-\x03'), None, 'UTF-16 body name'),   # patched below
    site(0x600a7354, s('OM-3            '), s('OM-1            '), 'name table 2: padded body name'),
    site(0x600a8864, s('OM-3'), s('OM-1'), 'name block 0x62f (the registry string the port redirected)'),
    site(0x612ea12c, s('E147????BIN'), s('E143????BIN'), 'firmware file name pattern 1'),
    site(0x612eaeab, s('E147????BIN'), s('E143????BIN'), 'firmware file name pattern 2'),
]
# UTF-16LE "O M - 3" -> "O M - 1" (only the digit byte changes)
NAME_SITES[1] = site(0x600a733e, b'3', b'1', 'UTF-16 body name: digit 3 -> 1')

# model code 0x1470 -> 0x1430 in the update-header validator (9 compares: the entry check and
# cases 0x41..0x51; E143's own firmware has 9 x cmp 0x1430 here), one mov, two hex-digit builders, one ASCII digit
MODEL_CODE_SITES = [
    site(0x6106c668, 'fac87014', 'fac83014', 'validator: head.model == body model (entry check)'),
    site(0x6106c847, 'fac87014', 'fac83014', 'validator case 0x41 (the reference port changed this one)'),
    site(0x6106c88d, 'fac87014', 'fac83014', 'validator case 0x56'),
    site(0x6106c8d3, 'fac87014', 'fac83014', 'validator case 0x54'),
    site(0x6106c912, 'fac87014', 'fac83014', 'validator case 0x44'),
    site(0x6106c962, 'fac87014', 'fac83014', 'validator case 0x49'),
    site(0x6106ca20, 'fac87014', 'fac83014', 'validator case 0x4d'),
    site(0x6106ca6a, 'fac87014', 'fac83014', 'validator case 0x4b'),
    site(0x6106caf1, 'fac87014', 'fac83014', 'validator case 0x51 (the reference port changed this one)'),
    site(0x6106d4cb, '2c7014', '2c3014', 'validator: model written into a synthesised header'),
    site(0x6181baf0, '2c7014', '2c3014', 'model code -> hex digit string (builder 1)'),
    site(0x618d520b, '2d7014', '2d3014', 'model code -> hex digit string (builder 2)'),
    site(0x6044adfc, '8037', '8033', 'ASCII "1470" -> "1430": the third digit'),
]

# version 0x1100 -> 0x1900 (OM-1 v1.9's number, as the reference port and the head's version)
VERSION_SITES = [
    site(0x60068b56, '2c0011', '2c0019', 'version constant (stored in the system info global)'),
    site(0x602f94cd, '2c0011', '2c0019', 'version stored in the body info record (branch 1)'),
    site(0x602f955c, '2c0011', '2c0019', 'version stored in the body info record (branch 2)'),
    site(0x6181bb8e, '2c0011', '2c0019', 'version -> hex digit string (builder 1)'),
    site(0x6189eb1a, '2c0011', '2c0019', 'version in a message'),
    site(0x618b6710, '2c0011', '2c0019', 'version in a message'),
    site(0x618bba2f, '2c0011', '2c0019', 'get_version(): mov 0x1100,d0 ; retf'),
    site(0x618bbd10, '2c0011', '2c0019', 'version in a message'),
    site(0x618d52bb, '2c0011', '2c0019', 'version -> hex digit string (builder 2)'),
    # the system info dump builds the version from two bytes and shifts it; force 0x1900 instead.
    # The reference port wrote `mov 0x1900,d2 ; bra +5` and landed one byte short of its target
    # (on the last byte of the asl: a `clr d2`), so its value never arrived. Here the branch
    # goes to the instruction after the shift (`mov d2,a1`).
    site(0x60218d77, 'f8ba15f8bb14f8c208f21e', '2e0019ca08cbcbcbcbcbcb', 'system info dump: version forced to 0x1900'),
    site(0x600bb0d0, '00000000', '00001900', 'version in a {key, value} table (key 0x1c082)'),
]

# ---- the OM-1 body ------------------------------------------------------------------------------------------
# OM-1 II keeps the sound area at 0x4e3e0000..0x4e4e0000; the OM-1 has it at 0x4e420000..0x4e460000
# (OM-1 v1.9 has exactly these five immediates): a range check, the resource loader's index base, two sub-indexes.
SOUND_SITES = [
    site(0x60021775, 'fcce00003e4e', 'fcce0000424e', 'sound area base 0x4e3e0000 -> 0x4e420000 (range check)'),
    site(0x6002177e, 'fccd0000424e', 'fccd0000464e', 'sound area end  0x4e4e0000 -> 0x4e460000 (range check)'),
    site(0x601d6a99, 'fcdc00003e4e', 'fcdc0000424e', 'sound area base (resource loader index)'),
    site(0x601d7847, 'fcdd00003e4e', 'fcdd0000424e', 'sound area base (sub-index)'),
    site(0x601d7864, 'fcdd00003e4e', 'fcdd0000424e', 'sound area base (sub-index)'),
]
LENS_SYNC_SITES = [
    # (exactly the reference port's five bytes: the movbu and the cmp go, the bne that follows stays)
    site(0x6031aa6d, 'f8b83aa001', 'ca3fcbcbcb', 'lens sync: skip the index-1 test, go to the clamp below (the bne stays)'),
    site(0x6031aaac, 'f1effccc06e831604204f0633e4208f0612248', 'f8b83ba006c7078006f8923bf8b83aa001cab5',
         'lens sync: clamp the index (sp+59) to 6, redo the test (cmp 1), re-join at the bne (the reference port\'s trampoline)'),
    site(0x6031aaaa, 'c82f', 'ca2f', 'lens sync: never take the log block'),
    site(0x6031a866, 'f90207', 'f90206', 'lens sync: multiplier of index 7 is 6 (OM-1 has no 7th index)'),
]
OTHER_SITES = [
    site(0x60319b8c, '2c0001', '2c0000', 'lens module: unknown mode gives step 0 instead of +1'),
    site(0x605430cd, 'fccc0044fd4d', 'fccc001cfd51', 'init table: range 1 upper limit 77.99 -> 81.99 (the reference port\'s value)'),
    site(0x605430d3, 'fccd000cfe31', 'fccd0034fe2d', 'init table: range 1 lower limit 49.99 -> 45.99 (the reference port\'s value)'),
]
FS1_SITES = [
    site(0x602fdc7b, 'c904', 'cbcb', 'focus stacking: lens capability check bypassed (caduceus fs1, as in the reference port)'),
]

# what the reference port did to E146 that this build deliberately does not do to E147's main block
NOT_APPLIED = [
    'name lookups moved from string block 0x62f to 0x5cf (15 sites): here the block\'s own string is renamed instead',
    'init table constants (function A: 8 entries, function B: 6 entries) and five range constants: OM-3 already has '
    'the values the reference port chose (they were taken from the OM-3 firmware)',
    'two entries in debug command tables (0x0e -> 0x0c, 7 -> 6 twice): no effect on camera operation',
]

# where this build does what the reference port evidently meant, not what its bytes do
DIFFERS_FROM_REFERENCE = [
    'system info dump: the reference port\'s `bra +5` lands one byte short of its target (a `clr d2`), so its 0x1900 '
    'never arrived; here the branch reaches `mov d2,a1` and the version does',
    'validator: the reference port changed 2 of the 9 `cmp 0x1460` (E146 already accepted 0x1430 at the entry check); '
    'E147\'s entry check only accepts 0x1470, so all 9 are 0x1430 here, as they are in OM-1 v1.9',
]


def sha256(b):
    return hashlib.sha256(b).hexdigest()


def apply_patches(body, patches, label):
    """-> (patched body, covered offsets, offsets whose byte really differs from stock)"""
    out = bytearray(body)
    covered, changed = set(), set()
    for addr, old, new, note in patches:
        off = addr - BASE
        if len(old) != len(new):
            raise SystemExit(f'{label}: {addr:#010x}: old/new length differ ({note})')
        have = bytes(out[off:off + len(old)])
        if have != old:
            raise SystemExit(f'{label}: {addr:#010x}: expected {old.hex()}, found {have.hex()}  [{note}]')
        span = set(range(off, off + len(old)))
        if covered & span:
            raise SystemExit(f'{label}: {addr:#010x}: overlaps another patch  [{note}]')
        out[off:off + len(new)] = new
        covered |= span
        changed |= {off + k for k in range(len(new)) if new[k] != old[k]}
    return bytes(out), covered, changed


def load_blocks(path):
    raw = Path(path).read_bytes()
    blocks, end = olyfw.walk(raw)
    if end != len(raw) or any(b[2] is None for b in blocks):
        raise SystemExit(f'{path}: not a clean Olympus container')
    for off, hd, _ in blocks:
        if not hd['cksum_ok']:
            raise SystemExit(f'{path}: block at {off:#x} fails its checksum')
    return raw, blocks


def rebuild(tail0, flags, head, body):
    """container bytes of one block: head + re-scrambled body + the source's tail (model/version set, checksum)"""
    tail = bytearray(tail0)
    tail[2:4] = head[2:4]
    tail[0x10:0x12] = head[0x10:0x12]
    tail[0x1c:0x20] = b'\0\0\0\0'
    encoded = olyfw.scramble(body) if flags != 0 else body
    cks = (-(olyfw.sum32(head) + olyfw.sum32(body) + olyfw.sum32(tail))) & 0xFFFFFFFF
    tail[0x1c:0x20] = cks.to_bytes(4, 'little')
    assert len(head) == 32 and len(tail) == 32 and len(encoded) > 0
    assert (olyfw.descramble(encoded) if flags != 0 else encoded) == body
    return head + encoded + bytes(tail)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--stock', required=True, help='the stock OM-3 v1.1 file')
    ap.add_argument('--reference', default=None,
                    help='the reference E146->E143 port file (default: OM1-2-PORT-VERSION.BIN next to --stock): its block heads and '
                         'tails are reused as they are, and by default its startup/updater block')
    ap.add_argument('--out', required=True)
    ap.add_argument('--no-fs1', action='store_true')
    ap.add_argument('--blk3', default='port',
                    help='startup/updater block: port[:FILE] (the reference port\'s, default) | stock (OM-3\'s) | e143[:FILE]')
    ap.add_argument('--blk5', default='e143',
                    help='SCPU block: e143[:FILE] (the OM-1\'s, the image every OM-1 runs, default) | stock (OM-3\'s)')
    ap.add_argument('--dump-sites', action='store_true', help='print what stock E147 has at every site and exit')
    a = ap.parse_args()

    reference = a.reference or str(Path(a.stock).with_name('OM1-2-PORT-VERSION.BIN'))
    raw, blocks = load_blocks(a.stock)
    got = sha256(raw)
    if got != STOCK_E147_SHA256:
        raise SystemExit(f'{a.stock}: sha256 {got} is not the stock OM-3 v1.1 file ({STOCK_E147_SHA256})')
    main_blk = blocks[0][2]
    if hashlib.sha256(main_blk).hexdigest() != '5e8d376e9111a44ac0352f26030d7c1b17026d42c45f3600cfa02a0e8c5b7d59':
        raise SystemExit('the main block is not the stock OM-3 v1.1 one')
    ref_raw, ref_blocks = load_blocks(reference)
    got = sha256(ref_raw)
    if got != REFERENCE_PORT_SHA256:
        raise SystemExit(f'{reference}: sha256 {got} is not the reference port file ({REFERENCE_PORT_SHA256})')
    if len(ref_blocks) != len(blocks):
        raise SystemExit(f'{reference}: {len(ref_blocks)} blocks, the OM-3 file has {len(blocks)}')

    patches = NAME_SITES + MODEL_CODE_SITES + VERSION_SITES + SOUND_SITES + LENS_SYNC_SITES + OTHER_SITES
    if not a.no_fs1:
        patches += FS1_SITES

    if a.dump_sites:
        for addr, old, new, note in patches:
            off = addr - BASE
            have = main_blk[off:off + len(old)]
            flag = 'ok ' if have == old else 'DIFF'
            print(f'{flag} {addr:#010x} stock {have.hex():<24} want {old.hex():<24} -> {new.hex():<24} {note}')
        return

    body, covered, changed = apply_patches(main_blk, patches, 'main block')
    print(f'main block: {len(patches)} patches over {len(covered)} bytes, {len(changed)} bytes changed')

    out = bytearray()
    report, expect = [], []      # expect: (head, tail without its checksum, body) every output block must have
    for n, (off, hd, stock_body) in enumerate(blocks):
        # Heads and tails are the reference port's, byte for byte: these are the ones the OM-1 is known to accept
        # (model 1430 everywhere, main block version 0x1900; the OM-1 refused a file whose head version was altered).
        # The layouts agree block by block, so the same heads describe this file too. The one field that would
        # otherwise differ is the images block's version: OM-3 says 0x1000, OM-1 v1.9 and the reference port 0x0100.
        roff, rhd, _ = ref_blocks[n]
        if (hd['load'], hd['len'], hd['flags']) != (rhd['load'], rhd['len'], rhd['flags']):
            raise SystemExit(f'block {n}: OM-3 loads {hd["load"]:#x} len {hd["len"]:#x} flags {hd["flags"]:#06x}, '
                             f'the reference port {rhd["load"]:#x} len {rhd["len"]:#x} flags {rhd["flags"]:#06x}')
        head = ref_raw[roff:roff + 32]
        tail0 = ref_raw[roff + 32 + rhd['len']:roff + 64 + rhd['len']]
        if head[2:4] != MODEL_OM1 or (n == 0 and int.from_bytes(head[0x10:0x12], 'little') != VERSION):
            raise SystemExit(f'{reference}: unexpected head for block {n}: {head.hex()}')
        new_body = stock_body
        if n == 0:
            new_body = body
        else:
            choice = a.blk3 if n == 3 else a.blk5 if n == 5 else 'stock'
            kind, _, file = choice.partition(':')
            if kind == 'stock' and n in (3, 5):
                # OM-3's own block keeps OM-3's own head (the SCPU block's carries a content tag): a deviation
                head = raw[off:off + 32]
                tail0 = raw[off + 32 + hd['len']:off + 64 + hd['len']]
                head, tail0 = head[:2] + MODEL_OM1 + head[4:], tail0[:2] + MODEL_OM1 + tail0[4:]
                report.append(f'block {n}: OM-3\'s own block with its own head, only the model field set to 1430 '
                              f'(not the reference port\'s head)')
            elif kind != 'stock':
                if (n == 5 and kind != 'e143') or (n == 3 and kind not in ('port', 'e143')):
                    raise SystemExit(f'--blk{n}: cannot take that block from {kind}')
                src = file or (reference if kind == 'port' else str(Path(a.stock).with_name('OLY_E_143_1900_0000_0000.BIN')))
                sraw, sblocks = load_blocks(src)
                matches = [b for b in sblocks if b[1]['flags'] == hd['flags']]
                if len(matches) != 1 or matches[0][1]['len'] != hd['len']:
                    raise SystemExit(f'{src}: no single block with flags {hd["flags"]:#06x} and length {hd["len"]:#x}')
                soff, shd, new_body = matches[0]
                if (shd['load'], shd['len'], shd['flags']) != (hd['load'], hd['len'], hd['flags']) or \
                        sraw[soff:soff + 32] != head:
                    raise SystemExit(f'{src}: block {n} is not the same slot, or its head differs from the reference port\'s')
                report.append(f'block {n} (flags {hd["flags"]:#06x}): body from {Path(src).name}')
        if new_body != stock_body:
            report.append(f'block {n}: {sum(x != y for x, y in zip(new_body, stock_body))} body bytes differ from OM-3\'s')
        out += rebuild(tail0, hd['flags'], head, new_body)
        expect.append((head, tail0[:0x1c] + b'\0\0\0\0' + tail0[0x20:], new_body))
    assert len(out) == len(raw)

    # ---- verify: walk the result; every checksum; head, tail and body of every block as meant ----
    vraw = bytes(out)
    vblocks, vend = olyfw.walk(vraw)
    assert vend == len(vraw) and len(vblocks) == len(blocks) == len(expect)
    for n, ((o1, h1, b1), (o2, h2, b2), (head, tail, want_body)) in enumerate(zip(blocks, vblocks, expect)):
        assert o1 == o2 and h2['cksum_ok'], (n, h2)
        assert vraw[o2:o2 + 32] == head and b2 == want_body, n
        vtail = vraw[o2 + 32 + h2['len']:o2 + 64 + h2['len']]
        assert vtail[:0x1c] + b'\0\0\0\0' + vtail[0x20:] == tail, (n, 'tail')
        assert h2['model'] == '1430'
        for k in ('load', 'len', 'flags'):
            assert h1[k] == h2[k], (n, k)
    vbody = vblocks[0][2]
    diff = {i for i in range(len(vbody)) if vbody[i] != main_blk[i]}
    assert diff == changed, 'main block differs somewhere no patch says'
    Path(a.out).write_bytes(vraw)
    print(f'wrote {a.out} ({len(vraw)} bytes) sha256 {sha256(vraw)}')
    print(f'main block sha256 {sha256(vbody)}')
    print(f'heads and tails: those of {Path(reference).name} wherever the block is not OM-3\'s own '
          f'(model 1430, main block version {VERSION:#06x})')
    for line in report:
        print('  ' + line)
    print('not applied (by design):')
    for line in NOT_APPLIED:
        print('  - ' + line)
    if a.blk3.startswith('stock'):
        print('  - the startup/updater block\'s settings-layout adaptation: with --blk3 stock OM-3\'s own block is kept, '
              'which still has the later-generation settings constants (0x50c, 1300 ...)')
    print('where the result is not a byte-for-byte copy of the reference port:')
    for line in DIFFERS_FROM_REFERENCE:
        print('  - ' + line)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
