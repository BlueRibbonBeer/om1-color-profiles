#!/usr/bin/env python3
"""Build e14p-ccwheel-b-main.bin from e14p-base-main.bin + assembled hooks/cave + C3D data patches."""
import argparse
import hashlib
import json
import os
import re
import struct

HERE = os.path.dirname(os.path.abspath(__file__))
OMS = os.path.dirname(os.path.dirname(HERE))
SRC = os.path.join(OMS, 'out-fs1', 'e14p-base-main.bin')
DST = os.path.join(OMS, 'out-fs1', 'e14p-ccwheel-b-main.bin')
B = os.path.join(HERE, 'build')

BASE = 0x60021020
BODY = 0x1ffffc0
CAVE = 0x6030f05b
END1 = 0x60045f05
END1_OLD, END1_NEW = 0x6030d000, 0x60349990
END2 = 0x60045f0d
SEC1_MIN, SEC1_MAX = 0x6030d000, 0x6034d000
SEC2_MIN, SEC2_MAX = 0x606f7000, 0x60710000
SRC_SHA = '9c43cf0ff5ef7a97'

SITES = {
    0x61048dc5: ('hookC3DAllow',    bytes.fromhex('0414a4c80aa001c806a009c9048501841cde0000')),
    0x60b129df: ('hookVDPack',      bytes.fromhex('2c6702dd193a8dff0004')),
    0x60cc23fe: ('hookVDPack2',     bytes.fromhex('2c6702ddfa3f72ff0004')),
    0x61046648: ('hookStrokePaint', bytes.fromhex('fccdcdcc4c3f46048d900091')),
    0x60540c39: ('hookP',           bytes.fromhex('f042a00bc91d')),
    0x60ba9c4f: ('hookM',           bytes.fromhex('470c8793f1e2')),
    0x6006356f: ('hookS',           bytes.fromhex('9786831e92')),
    0x60063401: ('hookG',           bytes.fromhex('8782b000c912')),
    0x611a4a6f: ('hookWDec',        bytes.fromhex('cff0f8fefc')),
    0x611a4ae6: ('hookWInc',        bytes.fromhex('cff0f8fef8')),
    0x6045f8ab: ('hookLVZones',     bytes.fromhex('00db1c04f45048881e89a50cd4')),
    0x611a91b2: ('hookReset',       bytes.fromhex('cff0f8fef0')),
}


def _check_sources_freshness(sources_sha):
    for fn, expected_sha in sources_sha.items():
        p = os.path.join(HERE, fn)
        if os.path.isfile(p):
            got = hashlib.sha256(open(p, 'rb').read()).hexdigest()
            if got != expected_sha:
                print(f'[warn] {fn} modified since prebuilt.json was generated; re-run asm_ccwheel_b.sh to rebuild hooks')


def load_artifacts(use_prebuilt=False):
    sym_file = os.path.join(B, 'symbols.txt')
    text_file = os.path.join(B, 'text.bin')
    rel_file = os.path.join(B, 'relocs.json')
    if not use_prebuilt and os.path.isfile(sym_file) and os.path.isfile(text_file):
        syms = {}
        with open(sym_file, encoding='utf-8') as f:
            for line in f:
                parts = line.strip().split()
                if len(parts) >= 3:
                    syms[parts[2]] = int(parts[0], 16)
        secs = {'text': open(text_file, 'rb').read()}
        for _, (sec, _) in SITES.items():
            secs[sec] = open(os.path.join(B, sec + '.bin'), 'rb').read()
        base_cave, relocs = CAVE, []
        if os.path.isfile(rel_file):
            rmeta = json.load(open(rel_file, encoding='utf-8'))
            base_cave = int(rmeta['base_cave'], 0)
            relocs = rmeta['relocs']
        return syms, secs, base_cave, relocs

    pre_file = os.path.join(HERE, 'prebuilt.json')
    if not os.path.isfile(pre_file):
        raise SystemExit(f'Missing both {B} and {pre_file}')
    print('[info] loading prebuilt hook blobs from prebuilt.json')
    doc = json.load(open(pre_file, encoding='utf-8'))
    _check_sources_freshness(doc.get('sources_sha256', {}))
    syms = {k: int(v, 0) if isinstance(v, str) else int(v) for k, v in doc['symbols'].items()}
    secs = {k: bytes.fromhex(v) for k, v in doc['sections'].items()}
    base_cave = int(doc.get('base_cave', hex(CAVE)), 0)
    relocs = doc.get('relocs', [])
    return syms, secs, base_cave, relocs


def find_free_cave(data, size, preferred_addr, align=16, mod_phase=0):
    if preferred_addr % align == mod_phase:
        o = preferred_addr - BASE
        if 0 <= o and o + size <= len(data) and data[o:o + size] == b'\xff' * size:
            return preferred_addr
    for rlo, rhi in ((SEC1_MIN, SEC1_MAX), (SEC2_MIN, SEC2_MAX)):
        sub = data[rlo - BASE:rhi - BASE]
        for m in re.finditer(rb'\xff+', sub):
            run_lo = rlo + m.start()
            run_hi = rlo + m.end()
            cand = run_lo + ((mod_phase - (run_lo % align)) % align)
            if cand + size <= run_hi:
                return cand
    raise SystemExit(f'No free {size}-byte 0xFF cave in ROM sections 1/2 (align={align}, phase={mod_phase})')


def relocate_artifacts(syms, secs, base_cave, new_cave, relocs):
    if new_cave == base_cave:
        return syms, secs
    if not relocs:
        raise SystemExit('Cannot relocate .text cave: relocation table missing (re-run asm_ccwheel_b.sh).')
    delta = new_cave - base_cave
    if delta % 16 != 0:
        raise SystemExit(f'Cave relocation delta 0x{delta:x} is not 16-byte aligned')
    text_len = len(secs['text'])
    rel_secs = {k: bytearray(v) for k, v in secs.items()}
    for sec, off, sign in relocs:
        val = struct.unpack_from('<I', rel_secs[sec], off)[0]
        struct.pack_into('<I', rel_secs[sec], off, (val + sign * delta) & 0xFFFFFFFF)
    new_syms = {
        k: ((v + delta) & 0xFFFFFFFF) if (base_cave <= v < base_cave + text_len) else v
        for k, v in syms.items()
    }
    return new_syms, {k: bytes(v) for k, v in rel_secs.items()}


def patch_exact(data, addr, expected, new_bytes, label):
    assert len(expected) == len(new_bytes), (label, len(expected), len(new_bytes))
    o = addr - BASE
    got = bytes(data[o:o + len(expected)])
    if got != expected:
        raise SystemExit(f'{label} @ 0x{addr:08x}: stock mismatch {got.hex()} != {expected.hex()}')
    data[o:o + len(new_bytes)] = new_bytes
    print(f'0x{addr:08x} ({label}): {expected.hex()} -> {new_bytes.hex()}')


def main(src_path=None, dst_path=None, use_prebuilt=False):
    src = src_path or SRC
    dst = dst_path or DST
    syms, secs, base_cave, relocs = load_artifacts(use_prebuilt=use_prebuilt)

    raw = open(src, 'rb').read()
    if len(raw) != BODY:
        raise SystemExit(f'unexpected base image length: len={len(raw)} != {BODY}')
    data = bytearray(raw)
    sha = hashlib.sha256(raw).hexdigest()
    cur_end1 = struct.unpack_from('<I', data, END1 - BASE)[0]
    cur_end2 = struct.unpack_from('<I', data, END2 - BASE)[0]
    if not (SEC1_MIN <= cur_end1 <= SEC1_MAX):
        raise SystemExit(f'section end word 1 (0x{cur_end1:08x}) outside E14P bounds 0x{SEC1_MIN:08x}..0x{SEC1_MAX:08x}')
    if not (SEC2_MIN <= cur_end2 <= SEC2_MAX):
        raise SystemExit(f'section end word 2 (0x{cur_end2:08x}) outside E14P bounds 0x{SEC2_MIN:08x}..0x{SEC2_MAX:08x}')
    if sha.startswith(SRC_SHA):
        print(f'[ok] base image matches official E14P reference ({sha[:16]}...)')
    else:
        print(f'[ok] derived E14P base image ({sha[:16]}..., END1=0x{cur_end1:08x}, END2=0x{cur_end2:08x})')

    text_cave_addr = find_free_cave(data, len(secs['text']), base_cave, align=16, mod_phase=base_cave % 16)
    if text_cave_addr != base_cave:
        print(f'[reloc] 0x{base_cave:08x} occupied; relocating .text cave -> 0x{text_cave_addr:08x}')
        syms, secs = relocate_artifacts(syms, secs, base_cave, text_cave_addr, relocs)

    slot2_id_tab = syms['slot2_id_tab']
    print(f'slot2_id_tab = 0x{slot2_id_tab:08x}')

    # 1. Hook sites
    for addr, (sec, stock) in sorted(SITES.items()):
        blob = secs[sec]
        if len(blob) != len(stock):
            raise SystemExit(f'{sec}: {len(blob)} bytes != expected {len(stock)}')
        o = addr - BASE
        if bytes(data[o:o + len(stock)]) != stock:
            raise SystemExit(f'0x{addr:08x} ({sec}) stock mismatch: {bytes(data[o:o + len(stock)]).hex()}')
        if sec != 'hookC3DAllow':
            if blob[0] != 0xdc or any(b != 0xcb for b in blob[5:]):
                raise SystemExit(f'{sec}: expected jmp rel32 (+ nops), got {blob.hex()}')
            rel = struct.unpack_from('<i', blob, 1)[0]
            print(f'0x{addr:08x} ({sec}): {stock.hex()} -> jmp 0x{(addr + rel) & 0xFFFFFFFF:08x}')
        else:
            print(f'0x{addr:08x} ({sec}): {stock.hex()} -> {blob.hex()}')
        data[o:o + len(stock)] = blob

    # 2. Cave code + slot2_id_tab + state flags
    code = secs['text']
    c = text_cave_addr - BASE
    assert data[c:c + len(code)] == b'\xff' * len(code)
    data[c:c + len(code)] = code
    print(f'cave 0x{text_cave_addr:08x}: {len(code)} B (end 0x{text_cave_addr + len(code):08x})')

    # 3. C3D slot 2 atlas & image ID tables + centering floats + VARIOUS_DRAW type 0 -> api 5
    patch_exact(data, 0x612cb204, b'\x00' * 8, struct.pack('<II', 0x612cb1e0, 1), 'slot2_atlas_ptr')
    patch_exact(data, 0x612cb0fc, b'\x00' * 8, struct.pack('<II', slot2_id_tab, 26), 'slot2_id_ptr')
    patch_exact(data, 0x61046d15, struct.pack('<f', 3.0),   struct.pack('<f', 12.0),  'wheel_x')
    patch_exact(data, 0x61046d1b, struct.pack('<f', -3.0),  struct.pack('<f', 12.0),  'wheel_y')
    patch_exact(data, 0x61046f78, struct.pack('<f', -4.0),  struct.pack('<f', -8.0),  'tick_x')
    patch_exact(data, 0x61046f8d, struct.pack('<f', -4.0),  struct.pack('<f', -8.0),  'tick_y')
    patch_exact(data, 0x61046fb1, struct.pack('<f', -8.0),  struct.pack('<f', -16.0), 'dot_x')
    patch_exact(data, 0x61046fea, struct.pack('<f', -8.0),  struct.pack('<f', -16.0), 'dot_y')
    patch_exact(data, 0x60e65578, struct.pack('<I', 0x60bb9623), struct.pack('<I', 0x60bb962b), 'vd_type0_to_api5')
    patch_exact(data, 0x612ca1d8, struct.pack('<I', 0x61045a3d), struct.pack('<I', 0x610459ff), 'c3d_cc2_heap_21mb')
    patch_exact(data, 0x604a53b5, bytes.fromhex('c818'), bytes.fromhex('cbcb'), 'isp_n11_no_bit19')

    # 3b. Polygon fill transparency (0.50 -> 0.20) + ~1.5x scaled wheel rect (m0 LCD + m4/m5/m6 EVF) + 12-zone top-right swatch mapping
    patch_exact(data, 0x61046690, struct.pack('<f', 0.5), struct.pack('<f', 0.2), 'cc2_fill_alpha_020')
    patch_exact(data, 0x612cb874, struct.pack('<4H', 256, 256, 432, 112), struct.pack('<4H', 384, 384, 368, 112), 'cc2_rect_m0_lcd')
    patch_exact(data, 0x612cb8d4, struct.pack('<4H', 368, 368, 608, 163), struct.pack('<4H', 568, 568, 946, 248), 'cc2_rect_m4_lcd')
    patch_exact(data, 0x612cb8ec, struct.pack('<4H', 368, 368, 608, 163), struct.pack('<4H', 568, 568, 946, 248), 'cc2_rect_m5_lcd')
    patch_exact(data, 0x612cb904, struct.pack('<4H', 410, 410, 563, 179), struct.pack('<4H', 640, 640, 908, 280), 'cc2_rect_m6_evf')
    sw_old = b''.join(struct.pack('<II', k, v) for k, v in enumerate([1, 2, 2, 3, 3, 3, 3, 3, 4, 4, 4, 4]))
    sw_new = b''.join(struct.pack('<II', k, v) for k, v in enumerate([2, 2, 3, 3, 4, 4, 5, 5, 6, 6, 7, 7]))
    patch_exact(data, 0x615026b0, sw_old, sw_new, 'swatch_tab_wheel')
    patch_exact(data, 0x61519120, sw_old, sw_new, 'swatch_tab_pmstrip')
    patch_exact(data, 0x61602898, sw_old, sw_new, 'swatch_tab_liveinfo')

    # 4. Section 1 & 2 end words
    used_end = text_cave_addr + len(code)
    if SEC1_MIN <= text_cave_addr < SEC1_MAX:
        if cur_end1 == END1_OLD and used_end <= END1_NEW:
            new_end1 = END1_NEW
        else:
            new_end1 = max(cur_end1, (used_end + 0xFF) & ~0xFF)
        assert new_end1 <= SEC1_MAX, f'Section 1 end overflow: 0x{new_end1:08x}'
        struct.pack_into('<I', data, END1 - BASE, new_end1)
        print(f'section end word 1: 0x{cur_end1:08x} -> 0x{new_end1:08x}')
    elif SEC2_MIN <= text_cave_addr < SEC2_MAX:
        new_end2 = max(cur_end2, (used_end + 0xFF) & ~0xFF)
        assert new_end2 <= SEC2_MAX, f'Section 2 end overflow: 0x{new_end2:08x}'
        struct.pack_into('<I', data, END2 - BASE, new_end2)
        print(f'section end word 2: 0x{cur_end2:08x} -> 0x{new_end2:08x}')

    out = bytes(data)
    os.makedirs(os.path.dirname(os.path.abspath(dst)), exist_ok=True)
    open(dst, 'wb').write(out)
    main_sha = hashlib.sha256(out).hexdigest()
    print(f'wrote {dst}\n  sha256 {main_sha}')
    print(f'  differs from base in {sum(1 for x, y in zip(raw, out) if x != y)} bytes')
    return main_sha


def parse_args(argv=None):
    ap = argparse.ArgumentParser(description='Patch e14p-base-main.bin into e14p-ccwheel-b-main.bin')
    ap.add_argument('--base', default=SRC, help='Path to descrambled base main block (e14p-base-main.bin)')
    ap.add_argument('--out', default=DST, help='Path to output patched main block')
    ap.add_argument('--prebuilt', action='store_true', help='Force loading hook blobs from prebuilt.json')
    return ap.parse_args(argv)


if __name__ == '__main__':
    args = parse_args()
    main(args.base, args.out, use_prebuilt=args.prebuilt)
