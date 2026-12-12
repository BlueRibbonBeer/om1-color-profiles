#!/usr/bin/env python3
"""Build patched CCWheel-B main block from an E14P (OM-1 II port) or E143 (OM-1 v1.9) base."""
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

SW_OLD = b''.join(struct.pack('<II', k, v) for k, v in enumerate([1, 2, 2, 3, 3, 3, 3, 3, 4, 4, 4, 4]))
SW_NEW = b''.join(struct.pack('<II', k, v) for k, v in enumerate([2, 2, 3, 3, 4, 4, 5, 5, 6, 6, 7, 7]))


def _common_c3d_patches(m0, m4, m5, m6, wx, wy, tx, ty, dx, dy, fa, sw1, sw2, sw3):
    return [
        (wx, struct.pack('<f', 3.0),   struct.pack('<f', 12.0),  'wheel_x'),
        (wy, struct.pack('<f', -3.0),  struct.pack('<f', 12.0),  'wheel_y'),
        (tx, struct.pack('<f', -4.0),  struct.pack('<f', -8.0),  'tick_x'),
        (ty, struct.pack('<f', -4.0),  struct.pack('<f', -8.0),  'tick_y'),
        (dx, struct.pack('<f', -8.0),  struct.pack('<f', -16.0), 'dot_x'),
        (dy, struct.pack('<f', -8.0),  struct.pack('<f', -16.0), 'dot_y'),
        (fa, struct.pack('<f', 0.5),   struct.pack('<f', 0.2),   'cc2_fill_alpha_020'),
        (m0, struct.pack('<4H', 256, 256, 432, 112), struct.pack('<4H', 384, 384, 368, 112), 'cc2_rect_m0_lcd'),
        (m4, struct.pack('<4H', 368, 368, 608, 163), struct.pack('<4H', 568, 568, 946, 248), 'cc2_rect_m4_lcd'),
        (m5, struct.pack('<4H', 368, 368, 608, 163), struct.pack('<4H', 568, 568, 946, 248), 'cc2_rect_m5_lcd'),
        (m6, struct.pack('<4H', 410, 410, 563, 179), struct.pack('<4H', 640, 640, 908, 280), 'cc2_rect_m6_evf'),
        (sw1, SW_OLD, SW_NEW, 'swatch_tab_wheel'),
        (sw2, SW_OLD, SW_NEW, 'swatch_tab_pmstrip'),
        (sw3, SW_OLD, SW_NEW, 'swatch_tab_liveinfo'),
    ]


TARGETS = {
    'e14p': {
        'src_sha': '9c43cf0ff5ef7a97',
        'cave': 0x6030f05b,
        'end1': 0x60045f05, 'end1_old': 0x6030d000, 'end1_new': 0x60349990,
        'end2': 0x60045f0d,
        'sec1_min': 0x6030d000, 'sec1_max': 0x6034d000,
        'sec2_min': 0x606f7000, 'sec2_max': 0x60710000,
        'prebuilt_file': 'prebuilt.json',
        'build_sub': '',
        'ld_file': 'ccwheel_b.ld',
        'anchors': (
            (0x6006356f, bytes.fromhex('9786831e92'), 'hookS'),
            (0x60540c39, bytes.fromhex('f042a00bc91d'), 'hookP'),
            (0x61048dc5, bytes.fromhex('0414a4c80aa001c806a009c9048501841cde0000'), 'hookC3DAllow'),
            (0x611a91b2, bytes.fromhex('cff0f8fef0'), 'hookReset'),
        ),
        'sites': {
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
        },
        'c3d': {
            'slot2_atlas_ptr': 0x612cb204, 'slot2_atlas_entry': 0x612cb1e0,
            'slot2_id_ptr': 0x612cb0fc,
            'static': _common_c3d_patches(
                0x612cb874, 0x612cb8d4, 0x612cb8ec, 0x612cb904,
                0x61046d15, 0x61046d1b, 0x61046f78, 0x61046f8d, 0x61046fb1, 0x61046fea,
                0x61046690, 0x615026b0, 0x61519120, 0x61602898,
            ) + [
                (0x60e65578, struct.pack('<I', 0x60bb9623), struct.pack('<I', 0x60bb962b), 'vd_type0_to_api5'),
                (0x612ca1d8, struct.pack('<I', 0x61045a3d), struct.pack('<I', 0x610459ff), 'c3d_cc2_heap_21mb'),
                (0x604a53b5, bytes.fromhex('c818'), bytes.fromhex('cbcb'), 'isp_n11_no_bit19'),
            ],
        },
    },
    'e143': {
        'src_sha': '7f791611580925f3',
        'cave': 0x602f505b,
        'end1': 0x60045e3a, 'end1_old': 0x602f5000, 'end1_new': None,
        'end2': 0x60045e42,
        'sec1_min': 0x602f5000, 'sec1_max': 0x6034d000,
        'sec2_min': 0x60714eb4, 'sec2_max': 0x60750800,
        'prebuilt_file': 'prebuilt_e143.json',
        'build_sub': 'e143',
        'ld_file': 'ccwheel_b_e143.ld',
        'anchors': (
            (0x60062968, bytes.fromhex('9786831e92'), 'hookS'),
            (0x6056398e, bytes.fromhex('f042a00bc91d'), 'hookP'),
            (0x6103eab1, bytes.fromhex('0414a4c806a001c9048501841cde0000'), 'hookC3DAllow'),
            (0x6119a120, bytes.fromhex('cff0f8fef0'), 'hookReset'),
        ),
        'sites': {
            0x6103eab1: ('hookC3DAllow',    bytes.fromhex('0414a4c806a001c9048501841cde0000')),
            0x60b075c5: ('hookVDPack',      bytes.fromhex('2c6702dd00e68dff0004')),
            0x60cb3a74: ('hookVDPack2',     bytes.fromhex('2c6702dd512173ff0004')),
            0x6103c54e: ('hookStrokePaint', bytes.fromhex('fccdcdcc4c3f46048d900091')),
            0x6056398e: ('hookP',           bytes.fromhex('f042a00bc91d')),
            0x60b9ce94: ('hookM',           bytes.fromhex('470c8793f1e2')),
            0x60062968: ('hookS',           bytes.fromhex('9786831e92')),
            0x600627fa: ('hookG',           bytes.fromhex('8782b000c912')),
            0x61195a51: ('hookWDec',        bytes.fromhex('cff0f8fefc')),
            0x61195ac8: ('hookWInc',        bytes.fromhex('cff0f8fef8')),
            0x604681b8: ('hookLVZones',     bytes.fromhex('00db1c04f45048881e89a50cd4')),
            0x6119a120: ('hookReset',       bytes.fromhex('cff0f8fef0')),
        },
        'c3d': {
            'slot2_atlas_ptr': 0x612b2b20, 'slot2_atlas_entry': 0x612b2b04,
            'slot2_id_ptr': 0x612b2a28,
            'static': _common_c3d_patches(
                0x612b30e4, 0x612b3144, 0x612b315c, 0x612b3174,
                0x6103cba5, 0x6103cbab, 0x6103ce08, 0x6103ce1d, 0x6103ce41, 0x6103ce7a,
                0x6103c596, 0x614e387c, 0x614f9fcc, 0x615c3874,
            ) + [
                (0x60e52300, struct.pack('<I', 0x60babdf6), struct.pack('<I', 0x60babdfe), 'vd_type0_to_api5'),
                (0x612b1b28, struct.pack('<I', 0x6103bb57), struct.pack('<I', 0x6103bb32), 'c3d_cc2_heap_21mb'),
                (0x604b2b30, bytes.fromhex('c818'), bytes.fromhex('cbcb'), 'isp_n11_no_bit19'),
            ],
        },
    },
}


def detect_target(raw):
    if len(raw) != BODY:
        raise SystemExit(f'unexpected base image length: len={len(raw)} != {BODY}')
    matches = []
    for tname, cfg in TARGETS.items():
        e1 = struct.unpack_from('<I', raw, cfg['end1'] - BASE)[0]
        e2 = struct.unpack_from('<I', raw, cfg['end2'] - BASE)[0]
        if cfg['sec1_min'] <= e1 <= cfg['sec1_max'] and cfg['sec2_min'] <= e2 <= cfg['sec2_max']:
            if all(raw[a - BASE:a - BASE + len(w)] == w for a, w, _ in cfg['anchors']):
                matches.append(tname)
    if len(matches) == 1:
        return matches[0]
    raise SystemExit(
        'Image is neither an unpatched compatible E14P (OM-1 II port) nor E143 (OM-1 v1.9) firmware.'
    )


def _check_sources_freshness(sources_sha, pre_name, ld_name):
    for fn, expected_sha in sources_sha.items():
        p = os.path.join(HERE, fn)
        if os.path.isfile(p):
            got = hashlib.sha256(open(p, 'rb').read()).hexdigest()
            if got != expected_sha:
                tflag = ' e143' if ld_name.endswith('_e143.ld') else ''
                print(f'[warn] {fn} modified since {pre_name} was generated; re-run asm_ccwheel_b.sh{tflag} to rebuild hooks')


def load_artifacts(use_prebuilt=False, target='e14p'):
    cfg = TARGETS[target]
    bsub = os.path.join(B, cfg['build_sub']) if cfg['build_sub'] else B
    sym_file = os.path.join(bsub, 'symbols.txt')
    text_file = os.path.join(bsub, 'text.bin')
    rel_file = os.path.join(bsub, 'relocs.json')
    if not use_prebuilt and os.path.isfile(sym_file) and os.path.isfile(text_file):
        syms = {}
        with open(sym_file, encoding='utf-8') as f:
            for line in f:
                parts = line.strip().split()
                if len(parts) >= 3:
                    syms[parts[2]] = int(parts[0], 16)
        secs = {'text': open(text_file, 'rb').read()}
        for _, (sec, _) in cfg['sites'].items():
            secs[sec] = open(os.path.join(bsub, sec + '.bin'), 'rb').read()
        base_cave, relocs = cfg['cave'], []
        if os.path.isfile(rel_file):
            rmeta = json.load(open(rel_file, encoding='utf-8'))
            base_cave = int(rmeta['base_cave'], 0)
            relocs = rmeta['relocs']
        return syms, secs, base_cave, relocs

    pre_name = cfg['prebuilt_file']
    pre_file = os.path.join(HERE, pre_name)
    if not os.path.isfile(pre_file):
        raise SystemExit(f'Missing both {bsub} and {pre_file}')
    print(f'[info] loading prebuilt hook blobs from {pre_name}')
    doc = json.load(open(pre_file, encoding='utf-8'))
    _check_sources_freshness(doc.get('sources_sha256', {}), pre_name, cfg['ld_file'])
    syms = {k: int(v, 0) if isinstance(v, str) else int(v) for k, v in doc['symbols'].items()}
    secs = {k: bytes.fromhex(v) for k, v in doc['sections'].items()}
    base_cave = int(doc.get('base_cave', hex(cfg['cave'])), 0)
    relocs = doc.get('relocs', [])
    return syms, secs, base_cave, relocs


def find_free_cave(data, size, preferred_addr, sec1_range, sec2_range, align=16, mod_phase=0):
    if preferred_addr % align == mod_phase:
        o = preferred_addr - BASE
        if 0 <= o and o + size <= len(data) and data[o:o + size] == b'\xff' * size:
            return preferred_addr
    for rlo, rhi in (sec1_range, sec2_range):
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


def main(src_path=None, dst_path=None, use_prebuilt=False, target='auto'):
    src = src_path or SRC
    dst = dst_path or DST

    raw = open(src, 'rb').read()
    sha = hashlib.sha256(raw).hexdigest()
    if target == 'auto':
        target = detect_target(raw)
    cfg = TARGETS[target]

    syms, secs, base_cave, relocs = load_artifacts(use_prebuilt=use_prebuilt, target=target)
    data = bytearray(raw)
    cur_end1 = struct.unpack_from('<I', data, cfg['end1'] - BASE)[0]
    cur_end2 = struct.unpack_from('<I', data, cfg['end2'] - BASE)[0]
    if not (cfg['sec1_min'] <= cur_end1 <= cfg['sec1_max']):
        raise SystemExit(f'section end word 1 (0x{cur_end1:08x}) outside {target} bounds')
    if not (cfg['sec2_min'] <= cur_end2 <= cfg['sec2_max']):
        raise SystemExit(f'section end word 2 (0x{cur_end2:08x}) outside {target} bounds')
    if sha.startswith(cfg['src_sha']):
        print(f'[ok] base image matches official {target.upper()} reference ({sha[:16]}...)')
    else:
        print(f'[ok] derived {target.upper()} base image ({sha[:16]}..., END1=0x{cur_end1:08x}, END2=0x{cur_end2:08x})')

    text_cave_addr = find_free_cave(
        data, len(secs['text']), base_cave,
        (cfg['sec1_min'], cfg['sec1_max']), (cfg['sec2_min'], cfg['sec2_max']),
        align=16, mod_phase=base_cave % 16,
    )
    if text_cave_addr != base_cave:
        print(f'[reloc] 0x{base_cave:08x} occupied; relocating .text cave -> 0x{text_cave_addr:08x}')
        syms, secs = relocate_artifacts(syms, secs, base_cave, text_cave_addr, relocs)

    slot2_id_tab = syms['slot2_id_tab']
    print(f'slot2_id_tab = 0x{slot2_id_tab:08x}')

    # 1. Hook sites
    for addr, (sec, stock) in sorted(cfg['sites'].items()):
        blob = secs[sec]
        if len(blob) != len(stock):
            raise SystemExit(f'{sec}: {len(blob)} bytes != expected {len(stock)}')
        o = addr - BASE
        if bytes(data[o:o + len(stock)]) != stock:
            raise SystemExit(f'0x{addr:08x} ({sec}) stock mismatch: {bytes(data[o:o + len(stock)]).hex()}')
        if blob[0] == 0xdc and all(b == 0xcb for b in blob[5:]):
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

    # 3. C3D wheel data patches
    c3d = cfg['c3d']
    patch_exact(data, c3d['slot2_atlas_ptr'], b'\x00' * 8, struct.pack('<II', c3d['slot2_atlas_entry'], 1), 'slot2_atlas_ptr')
    patch_exact(data, c3d['slot2_id_ptr'], b'\x00' * 8, struct.pack('<II', slot2_id_tab, 26), 'slot2_id_ptr')
    for addr, old_b, new_b, label in c3d['static']:
        patch_exact(data, addr, old_b, new_b, label)

    # 4. Section 1 & 2 end words
    used_end = text_cave_addr + len(code)
    if cfg['sec1_min'] <= text_cave_addr < cfg['sec1_max']:
        if cfg['end1_new'] and cur_end1 == cfg['end1_old'] and used_end <= cfg['end1_new']:
            new_end1 = cfg['end1_new']
        else:
            new_end1 = max(cur_end1, (used_end + 0xFF) & ~0xFF)
        assert new_end1 <= cfg['sec1_max'], f'Section 1 end overflow: 0x{new_end1:08x}'
        struct.pack_into('<I', data, cfg['end1'] - BASE, new_end1)
        print(f'section end word 1: 0x{cur_end1:08x} -> 0x{new_end1:08x}')
    elif cfg['sec2_min'] <= text_cave_addr < cfg['sec2_max']:
        new_end2 = max(cur_end2, (used_end + 0xFF) & ~0xFF)
        assert new_end2 <= cfg['sec2_max'], f'Section 2 end overflow: 0x{new_end2:08x}'
        struct.pack_into('<I', data, cfg['end2'] - BASE, new_end2)
        print(f'section end word 2: 0x{cur_end2:08x} -> 0x{new_end2:08x}')

    out = bytes(data)
    os.makedirs(os.path.dirname(os.path.abspath(dst)), exist_ok=True)
    open(dst, 'wb').write(out)
    main_sha = hashlib.sha256(out).hexdigest()
    print(f'wrote {dst}\n  sha256 {main_sha}')
    print(f'  differs from base in {sum(1 for x, y in zip(raw, out) if x != y)} bytes')
    return main_sha


def parse_args(argv=None):
    ap = argparse.ArgumentParser(description='Patch an E14P or E143 base main block with CCWheel-B')
    ap.add_argument('--base', default=SRC, help='Path to descrambled base main block')
    ap.add_argument('--out', default=DST, help='Path to output patched main block')
    ap.add_argument('--target', choices=('auto', 'e14p', 'e143'), default='auto', help='Firmware lineage (default: auto)')
    ap.add_argument('--prebuilt', action='store_true', help='Force loading hook blobs from prebuilt JSON')
    return ap.parse_args(argv)


if __name__ == '__main__':
    args = parse_args()
    main(args.base, args.out, use_prebuilt=args.prebuilt, target=args.target)
