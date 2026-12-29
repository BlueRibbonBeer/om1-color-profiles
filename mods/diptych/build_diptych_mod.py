#!/usr/bin/env python3
"""Pure-Python dual-lineage patcher for OM-1 Half-Frame Diptych Mod (A53 + PlayDB/DCF v5.8).

Supports BOTH:
  - OM-1 II ported base (E146 -> E143 / E14P) — stock or derived mods (with/without CCWheel-5P / Crop Modes)
  - Stock OM-1 v1.9 (E143) — stock or derived mods (with/without CCWheel-5P / Crop Modes)

Requires only Python 3.8+ standard library (zero WSL / compiler at patch time).
Loads prebuilt.json / prebuilt_e143.json with independent Section 1 (.dp_boot) & Section 6 (.dp_ext)
0xFF cave allocation and two-section R_MN10300_32 / R_MN10300_PCREL32 relocation.
"""
import argparse
import json
import os
import struct

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = 0x60021020

DP_ASPECT_VAL = 8
DP_STR_TITLE = 0x7F80
DP_IC_LARGE = 0x7FD0
DP_RT_SIZES = {
    0:  (5184, 3888),
    13: (3200, 2400),
    11: (2560, 1920),
    8:  (1600, 1200),
}

DIPTYCH_TARGETS = {
    'e14p': {
        'label': 'OM-1 II ported (E146->E143 / E14P)',
        'prebuilt': 'prebuilt.json',
        'end1': 0x60045f05, 'sec1_min': 0x6030d000, 'sec1_max': 0x6034d000,
        'end2': 0x60045f0d, 'sec2_min': 0x606f7000, 'sec2_max': 0x60710000,
        'end6': 0x60045f1d, 'sec6_min': 0x60f3d000, 'sec6_max': 0x61035000,
        'hooks': {
            'hook_ic':      (0x610e9069, 6, bytes.fromhex('811da500c906'), 'dp_ic_next'),
            'hook_str':     (0x610e90fe, 6, bytes.fromhex('82cd16000000'), 'dp_str_next'),
            'hook_crg':     (0x611bb3eb, 6, bytes.fromhex('5c0870f85309'), 'dp_crg_next'),
            'hook_crs':     (0x60061204, 8, bytes.fromhex('470c93cd79fd0000'), 'dp_crs_next'),
            'hook_crb':     (0x6006128f, 6, bytes.fromhex('fccf80d273a3'), 'dp_crb_next'),
            'hook_clock':   (0x610f0ab8, 5, bytes.fromhex('fab48c01ac'), None),
            'hook_dp_img2': (0x60209455, 8, bytes.fromhex('5c045078aa00c827'), None),
            'hook_dp_lvl':  (0x602094e9, 5, bytes.fromhex('f82304f202'), None),
            'hook_dp_th':   (0x601e9d88, 8, bytes.fromhex('938002cda442b010'), None),
            'hook_dp_rv':   (0x60c0b624, 7, bytes.fromhex('fa00a001de0000'), None),
            'hook_cz1':     (0x60c0439e, 5, bytes.fromhex('cdbbf18010'), 'dp_cz1_next'),
            'hook_cz2':     (0x60c02eac, 5, bytes.fromhex('cdad068010'), 'dp_cz2_next'),
        },
        # hook_str also accepts Q-LUT's nop-padded stock variant
        'hook_str_alt': bytes.fromhex('7d32e9ffffff'),
        'gc269_sites': (
            0x6116fd2c, 0x6118c972, 0x6118dfef, 0x6118f311,
            0x611ba7d4, 0x611baf4b, 0x611d1547,
        ),
        'extra_gc269_sites': (
            (0x611c3cee, bytes.fromhex('f0083df82a0c21102c0d01f0f2'),   bytes.fromhex('3d2110')),
            (0x611d33ba, bytes.fromhex('f0083ff82a0c231c9d2c0d01f0f2'), bytes.fromhex('3f231c9d')),
            (0x611d9bc2, bytes.fromhex('f0083ff82a0c231c9d2c0d01f0f2'), bytes.fromhex('3f231c9d')),
            (0x612173cf, bytes.fromhex('f0082a04f82a0cf1e92c0d01f0f2'), bytes.fromhex('2a04f1e9')),
            (0x61217a5e, bytes.fromhex('f008f1e9f82a0c2c0d01f0f2'),     bytes.fromhex('f1e9')),
            (0x61217aec, bytes.fromhex('f0085d1cf82a0c2c0d01f0f2'),     bytes.fromhex('5d1c')),
            (0x6127e30d, bytes.fromhex('f0083df82a0c2108082c0d01f0f2'), bytes.fromhex('3d210808')),
        ),
        'jt_touch_scale': (0x60e81f94, 0x60bfd158, 0x60bfd1f0),
        'gv_fn': 0x610f1346,
        'frame_site': 0x61223aff,
        'label_sites': (0x611c6f21, 0x61220c04, 0x61220d3f),
        'gv_sites': (
            0x6121da72, 0x61223692, 0x61223d70, 0x61223ebc,
            0x61224073, 0x6122451b, 0x61224a4b, 0x61224cd9,
            0x61224ed2, 0x6122645e, 0x61229dd8, 0x61229f70,
        ),
        'w0': 0x606c5340, 'h0': 0x606c54f0,
        'rec_table': 0x60f08690, 'nrec': 20,
        'whc_main': 0x60647cf8, 'idwh_main': 0x60e8a870,
        'wh4': (
            0x6037c248, 0x6037c270, 0x6037c298, 0x6037c2c0, 0x6037c2e8, 0x6037c354,
            0x6037c37c, 0x6037c3a4, 0x6037c3cc, 0x6037c3f4, 0x6037c41c, 0x606a9f70,
        ),
        'whc6': (0x60647cfe, 0x606a9a5e, 0x606a9cf2, 0x606a9d34),
        'idwh8': (
            0x60361b8c, 0x60361be4, 0x60361c34, 0x60e8a550, 0x60e8a5a0, 0x60e8a5f0,
            0x60e8a640, 0x60e8a6e0, 0x60e8a780, 0x60e8a870, 0x60e8a910, 0x60e8a960, 0x60e8a9b0,
        ),
        'split9': (0x606c56a0, 0x606c56c4),
        'raw_af_jt': 0x606c523c,
        'disp_areas': (0x602db8b2, 0x602db8e6, 0x602db91a),
        'af_grids': (0x60a35436, 0x60a35462),
        'frame_boxes': (0x6060d928, 0x6060d9d8, 0x6060d980, 0x6060da30),
        'jts': (
            0x60e828d8, 0x60e82904, 0x60e82930, 0x60e84840,
            0x60e8d7d4, 0x60e8dd94, 0x60e9fa18, 0x60e752a0,
            0x60e828ac, 0x606c523c,
        ),
        'vr': 0x606008a0,
        'rr': 0x605c22fc,
        'sr': 0x61528dc0,
        'scp_ref_ptr': 0x61517938,
        'scp_ref_cnt': 0x6151793c,
        'menu_recs': (0x614f0400, 0x6154c15c, 0x6155b1d8),
        'ia_rec': 0x6153e8e0,
        'rt_ptrs': ((0x6128b193, True), (0x6128b1a6, False), (0x6128b1db, True)),
        'rt_bytes': (
            (0x6128b1ba, 'stride2'), (0x6128b1c9, 'count'), (0x6128b1cf, 'block'),
            (0x6128b1d6, 'block'), (0x6128b1ee, 'stride2'),
        ),
    },
    'e143': {
        'label': 'Stock OM-1 v1.9 (E143)',
        'prebuilt': 'prebuilt_e143.json',
        'end1': 0x60045e3a, 'sec1_min': 0x602f5000, 'sec1_max': 0x6034d000,
        'end2': 0x60045e42, 'sec2_min': 0x60714eb4, 'sec2_max': 0x60750800,
        'end6': 0x60045e52, 'sec6_min': 0x60f29000, 'sec6_max': 0x6102b000,
        'hooks': {
            'hook_ic':      (0x610dc004, 6, bytes.fromhex('811da500c906'), 'dp_ic_next'),
            'hook_str':     (0x610dc099, 6, bytes.fromhex('82cd16000000'), 'dp_str_next'),
            'hook_crg':     (0x611ac7c5, 6, bytes.fromhex('5c0870f85309'), 'dp_crg_next'),
            'hook_crs':     (0x600605fd, 8, bytes.fromhex('470c93cd79fd0000'), 'dp_crs_next'),
            'hook_crb':     (0x60060688, 6, bytes.fromhex('fccf80d273a3'), 'dp_crb_next'),
            'hook_clock':   (0x610e3a53, 5, bytes.fromhex('fab48c01ac'), None),
            'hook_dp_img2': (0x602032da, 8, bytes.fromhex('5c045078aa00c827'), None),
            'hook_dp_lvl':  (0x6020336e, 5, bytes.fromhex('f82304f202'), None),
            'hook_dp_th':   (0x601e4f6d, 8, bytes.fromhex('938002cdb441300c'), None),
            'hook_dp_rv':   (0x60bfbf25, 7, bytes.fromhex('fa00a001de0000'), None),
            'hook_cz1':     (0x60bf4dab, 5, bytes.fromhex('cdd3f18010'), 'dp_cz1_next'),
            'hook_cz2':     (0x60bf38d4, 5, bytes.fromhex('cdaa068010'), 'dp_cz2_next'),
        },
        'hook_str_alt': bytes.fromhex('7d32e9ffffff'),
        'gc269_sites': (
            0x61161660, 0x6117dbb5, 0x6117f232, 0x61180554,
            0x611abbae, 0x611ac325, 0x611c272f,
        ),
        'extra_gc269_sites': (
            (0x611b4bf8, bytes.fromhex('f0083df82a0c512c0d01f0f2'),     bytes.fromhex('3d51')),
            (0x611c46fe, bytes.fromhex('f0083ff82a0c231c9d2c0d01f0f2'), bytes.fromhex('3f231c9d')),
            (0x611cb0f3, bytes.fromhex('f0083ff82a0c231c9d2c0d01f0f2'), bytes.fromhex('3f231c9d')),
            (0x6120756c, bytes.fromhex('f0082a04f82a0cf1e92c0d01f0f2'), bytes.fromhex('2a04f1e9')),
            (0x61207bef, bytes.fromhex('f008f1e9f82a0c2c0d01f0f2'),     bytes.fromhex('f1e9')),
            (0x61207c7d, bytes.fromhex('f0085d1cf82a0c2c0d01f0f2'),     bytes.fromhex('5d1c')),
            (0x6126c054, bytes.fromhex('f0083df82a0c2108082c0d01f0f2'), bytes.fromhex('3d210808')),
        ),
        'jt_touch_scale': (0x60e6e698, 0x60bedc3a, 0x60bedcd2),
        'gv_fn': 0x610e42e1,
        'frame_site': 0x61213006,
        'label_sites': (0x611b7db5, 0x6121045e, 0x61210593),
        'gv_sites': (
            0x61212ba0, 0x61213277, 0x612133c3, 0x61213573,
            0x61213a12, 0x61213f1b, 0x61214198, 0x61214384,
            0x612158df, 0x612190c3, 0x6121925b,
        ),
        'w0': 0x606e0464, 'h0': 0x606e0614,
        'rec_table': 0x60ef4754, 'nrec': 20,
        'whc_main': 0x60661350, 'idwh_main': 0x60e77410,
        'wh4': (
            0x6037945c, 0x60379484, 0x603794ac, 0x603794d4, 0x603794fc, 0x6037955c,
            0x60379584, 0x603795ac, 0x603795d4, 0x603795fc, 0x60379624, 0x606c32f0,
        ),
        'whc6': (0x60661356, 0x606c2e0e, 0x606c30a2, 0x606c30e4),
        'idwh8': (
            0x60362dbc, 0x60362e14, 0x60362e64, 0x60e770f0, 0x60e77140, 0x60e77190,
            0x60e771e0, 0x60e77280, 0x60e77320, 0x60e77410, 0x60e774b0, 0x60e77500, 0x60e77550,
        ),
        'split9': (0x606e07c4, 0x606e07e8, 0x606e08cc),
        'raw_af_jt': 0x606e0360,
        'disp_areas': (0x602c4606, 0x602c463a, 0x602c466e),
        'af_grids': (0x60a1df96, 0x60a1dfc2),
        'frame_boxes': (0x60624ff8, 0x606250a8, 0x60625050, 0x60625100),
        'jts': (
            0x60e6efdc, 0x60e6f008, 0x60e6f034, 0x60e713e0,
            0x60e7a92c, 0x60e7aeec, 0x60e8cc4c, 0x60e61a98,
            0x60e6efb0, 0x606e0360,
        ),
        'vr': 0x60618288,
        'rr': 0x605dbb00,
        'sr': 0x61509580,
        'scp_ref_ptr': 0x614f8810,
        'scp_ref_cnt': 0x614f8814,
        'menu_recs': (0x614d0a94, 0x6152b97c, 0x6153a3ec),
        'ia_rec': 0x6151ee30,
        'rt_ptrs': ((0x61278a30, True), (0x61278a43, False), (0x61278a78, True)),
        'rt_bytes': (
            (0x61278a57, 'stride2'), (0x61278a66, 'count'), (0x61278a6c, 'block'),
            (0x61278a73, 'block'), (0x61278a8b, 'stride2'),
        ),
    },
}


def off(a):
    return a - BASE


def require(ok, msg):
    if not ok:
        raise SystemExit(f'ERROR: {msg}')


def find_asset(name):
    for p in (os.path.join(HERE, name), os.path.join(os.path.dirname(HERE), name)):
        if os.path.isfile(p):
            return p
    raise SystemExit(f'ERROR: Missing asset {name} in {HERE} or parent')


def find_free_cave(data, start_va, max_va, need_len, align=16):
    need = (need_len + 15) & ~15
    pos = start_va - BASE
    end = max_va - BASE
    ff_chunk = b'\xff' * need
    while pos + need <= end:
        rem = (BASE + pos) % align
        if rem:
            pos += align - rem
        if pos + need > end:
            break
        chunk = data[pos:pos + need]
        if chunk == ff_chunk:
            return BASE + pos
        last_nz = max(i for i, b in enumerate(chunk) if b != 0xFF)
        pos += last_nz + 1
    raise SystemExit(f'ERROR: No free {need}-byte 0xFF cave in 0x{start_va:08x}..0x{max_va:08x}')


def load_prebuilt(cfg):
    path = os.path.join(HERE, cfg['prebuilt'])
    with open(path, 'r', encoding='utf-8') as f:
        doc = json.load(f)
    sections = {k: bytearray(bytes.fromhex(v)) for k, v in doc['sections'].items()}
    ext_total = doc['ext_total_size']
    if len(sections['dp_ext']) < ext_total:
        sections['dp_ext'].extend(b'\x00' * (ext_total - len(sections['dp_ext'])))
    syms = {k: int(v, 16) for k, v in doc['symbols'].items()}
    return doc, sections, syms


def relocate_two_section(sections, syms, base_boot, base_ext, new_boot, new_ext, relocs):
    d_boot = new_boot - base_boot
    d_ext = new_ext - base_ext
    if d_boot == 0 and d_ext == 0:
        return sections, syms
    require((d_boot % 16) == 0 and (d_ext % 16) == 0, f'Misaligned delta: boot={d_boot:#x}, ext={d_ext:#x}')
    boot_end = base_boot + len(sections['dp_boot'])
    ext_end = base_ext + len(sections['dp_ext'])

    for sec, roff, rtype, kind in relocs:
        d_src = d_boot if sec == 'dp_boot' else (d_ext if sec == 'dp_ext' else 0)
        d_tgt = d_boot if kind == 'boot' else (d_ext if kind == 'ext' else 0)
        delta = d_tgt if rtype == 'R_MN10300_32' else (d_tgt - d_src)
        if delta == 0:
            continue
        buf = sections[sec]
        val = struct.unpack_from('<I', buf, roff)[0]
        struct.pack_into('<I', buf, roff, (val + delta) & 0xFFFFFFFF)

    new_syms = {}
    for k, v in syms.items():
        if base_boot <= v < boot_end:
            new_syms[k] = v + d_boot
        elif base_ext <= v < ext_end:
            new_syms[k] = v + d_ext
        else:
            new_syms[k] = v
    return sections, new_syms


def patch_row8_full43(data, cfg):
    def u16(va): return struct.unpack_from('<H', data, off(va))[0]
    def u32(va): return struct.unpack_from('<I', data, off(va))[0]
    def put16(va, v): struct.pack_into('<H', data, off(va), v)
    def put32(va, v): struct.pack_into('<I', data, off(va), v)
    def check_75(w, h, tag):
        require(h > 0 and abs(w / h - 7.0 / 5.0) < 0.04, f'{tag}: expected 7:5 row 8, got {w}x{h}')

    r1w = struct.unpack_from('<24H', data, off(cfg['w0']))
    r1h = struct.unpack_from('<24H', data, off(cfg['h0']))
    r8w = struct.unpack_from('<24H', data, off(cfg['w0']) + 48 * 7)
    r8h = struct.unpack_from('<24H', data, off(cfg['h0']) + 48 * 7)
    check_75(r8w[0], r8h[0], 'W0/H0')
    struct.pack_into('<24H', data, off(cfg['w0']) + 48 * 7, *r1w)
    struct.pack_into('<24H', data, off(cfg['h0']) + 48 * 7, *r1h)

    rec_upd = 0
    for k in range(cfg['nrec']):
        lst = u32(cfg['rec_table'] + 8 * k)
        by = {}
        a = lst
        while u32(a) != 128:
            by[u32(a)] = a
            a += 12
        if 1 in by and 8 in by:
            w1, h1 = u32(by[1] + 4), u32(by[1] + 8)
            w8, h8 = u32(by[8] + 4), u32(by[8] + 8)
            if (w8, h8) != (0, 0) and (w8, h8) != (w1, h1):
                check_75(w8, h8, f'rec_table[{k}]')
            put32(by[8] + 4, w1)
            put32(by[8] + 8, h1)
            rec_upd += 1

    m1 = struct.unpack_from('<3H', data, off(cfg['whc_main']) + 6)
    m8 = struct.unpack_from('<3H', data, off(cfg['whc_main']) + 48)
    check_75(m8[0], m8[1], 'whc_main')
    struct.pack_into('<3H', data, off(cfg['whc_main']) + 48, *m1)

    i1 = struct.unpack_from('<4H', data, off(cfg['idwh_main']))
    i8 = struct.unpack_from('<4H', data, off(cfg['idwh_main']) + 56)
    require(i1[0] == 1 and i8[0] == 8, f'idwh_main unexpected ids {i1[0]}, {i8[0]}')
    check_75(i8[2], i8[3], 'idwh_main')
    struct.pack_into('<4H', data, off(cfg['idwh_main']) + 56, 8, i1[1], i1[2], i1[3])

    for t in cfg['wh4']:
        w1, h1 = struct.unpack_from('<2H', data, off(t))
        w8, h8 = struct.unpack_from('<2H', data, off(t) + 4 * 7)
        check_75(w8, h8, f'wh4@{t:#x}')
        struct.pack_into('<2H', data, off(t) + 4 * 7, w1, h1)

    for t in cfg['whc6']:
        if t == cfg['whc_main'] + 6:
            continue
        r1 = struct.unpack_from('<3H', data, off(t))
        r8 = struct.unpack_from('<3H', data, off(t) + 6 * 7)
        check_75(r8[0], r8[1], f'whc6@{t:#x}')
        struct.pack_into('<3H', data, off(t) + 6 * 7, *r1)

    for t in cfg['idwh8']:
        if t == cfg['idwh_main']:
            continue
        r1 = struct.unpack_from('<4H', data, off(t))
        r8 = struct.unpack_from('<4H', data, off(t) + 8 * 7)
        require(r1[0] == 1 and r8[0] == 8, f'idwh8@{t:#x} unexpected ids {r1[0]}, {r8[0]}')
        check_75(r8[2], r8[3], f'idwh8@{t:#x}')
        struct.pack_into('<4H', data, off(t) + 8 * 7, 8, r1[1], r1[2], r1[3])

    for t in cfg['split9']:
        w1, h1 = u16(t), u16(t + 18)
        w8, h8 = u16(t + 2 * 7), u16(t + 18 + 2 * 7)
        check_75(w8, h8, f'split9@{t:#x}')
        put16(t + 2 * 7, w1)
        put16(t + 18 + 2 * 7, h1)

    j0 = u32(cfg['raw_af_jt'])
    j7 = u32(cfg['raw_af_jt'] + 4 * 7)
    put32(cfg['raw_af_jt'] + 4 * 7, j0)
    print(f'[diptych] row 8 promoted 7:5 -> full 4:3 (5184x3888): rec={rec_upd}, '
          f'wh4={len(cfg["wh4"])}, whc6={len(cfg["whc6"])}, idwh8={len(cfg["idwh8"])}, '
          f'split9={len(cfg["split9"])}, raw_af_jt[7]: {j7:#x}->{j0:#x}')


def patch_safe_rows_and_sweep(data, cfg):
    for va in cfg['disp_areas']:
        o = off(va)
        data[o + 8 * 4:o + 9 * 4] = data[o + 1 * 4:o + 2 * 4]
    for va in cfg['af_grids']:
        o = off(va)
        data[o + 8 * 4:o + 9 * 4] = data[o + 1 * 4:o + 2 * 4]
    for va in cfg['frame_boxes']:
        o = off(va)
        data[o + 8 * 8:o + 9 * 8] = data[o + 1 * 8:o + 2 * 8]
    for jt in cfg['jts']:
        o = off(jt)
        data[o + 8 * 4:o + 9 * 4] = data[o + 1 * 4:o + 2 * 4]

    # Fill row 8 in any remaining aspect-indexed area tables where row 8 is still (0, 0)
    # (when Crop Modes ran first, rows 5..7 are already non-zero; on stock, rows 5..8 are all 0).
    filled = []
    seen = set()
    z4 = bytes(4)
    pos = 0
    while True:
        zi = data.find(z4, pos)
        if zi == -1:
            break
        pos = zi + 1
        t = zi - 32  # row 8 is at +32
        if t < 0 or t % 2 or (BASE + t) in seen:
            continue
        rows = [struct.unpack_from('<HH', data, t + 4 * k) for k in range(11)]
        if rows[0] != (0, 0) or rows[8] != (0, 0):
            continue
        if not all(w and 64 <= w <= 4000 and h and 32 <= h <= 3000 for w, h in rows[1:5]):
            continue
        if not all(r == (0, 0) or (64 <= r[0] <= 4000 and 32 <= r[1] <= 3000) for r in rows[9:11]):
            continue
        if not all(r == (0, 0) or (64 <= r[0] <= 4000 and 32 <= r[1] <= 3000) for r in rows[5:8]):
            continue
        seen.add(BASE + t)
        struct.pack_into('<HH', data, t + 4 * 8, *rows[1])
        filled.append(f'0x{BASE + t:08x}')
    if filled:
        print(f'[diptych] row[8] zero-area tables filled from 4:3: {", ".join(filled)}')


def patch_aspect_menu(data, cfg, icons):
    def u16(va): return struct.unpack_from('<H', data, off(va))[0]
    def u32(va): return struct.unpack_from('<I', data, off(va))[0]
    def put16(va, v): struct.pack_into('<H', data, off(va), v & 0xFFFF)
    def put32(va, v): struct.pack_into('<I', data, off(va), v & 0xFFFFFFFF)

    vr = cfg['vr']
    v_ptr, v_cnt = u32(vr + 4), u16(vr + 12)
    cur_vals = list(data[off(v_ptr):off(v_ptr) + v_cnt])
    require(DP_ASPECT_VAL not in cur_vals, f'Aspect value {DP_ASPECT_VAL} already in VR vlist: {cur_vals}')
    new_vals = bytes(cur_vals + [DP_ASPECT_VAL])

    rr = cfg['rr']
    r_ptr, r_cnt = u32(rr + 8), u16(rr + 12)
    r_pairs = [struct.unpack_from('<HH', data, off(r_ptr) + 4 * i) for i in range(r_cnt)]
    r_pairs.append((DP_ASPECT_VAL, DP_ASPECT_VAL))
    new_rmap = b''.join(struct.pack('<HH', *p) for p in r_pairs)

    sr = cfg['sr']
    sr_cnt, sr_a_ptr, sr_b_ptr = u16(sr + 2), u32(sr + 4), u32(sr + 8)
    sr_a_rows = bytearray(data[off(sr_a_ptr):off(sr_a_ptr) + sr_cnt * 12])
    sr_b_rows = bytearray(data[off(sr_b_ptr):off(sr_b_ptr) + sr_cnt * 12])
    sr_a_f0, sr_a_p0 = struct.unpack_from('<II', sr_a_rows, 4)
    sr_b_f0, sr_b_p0 = struct.unpack_from('<II', sr_b_rows, 4)
    sr_a_rows += struct.pack('<III', DP_ASPECT_VAL, (DP_IC_LARGE << 16) | (sr_a_f0 & 0xFFFF), sr_a_p0)
    sr_b_rows += struct.pack('<III', DP_ASPECT_VAL, (DP_IC_LARGE << 16) | (sr_b_f0 & 0xFFFF), sr_b_p0)

    scp_ptr, scp_cnt = u32(cfg['scp_ref_ptr']), u32(cfg['scp_ref_cnt'])
    scp_rows = bytearray(data[off(scp_ptr):off(scp_ptr) + scp_cnt * 12])
    scp_f0, scp_p0 = struct.unpack_from('<II', scp_rows, 4)
    scp_rows += struct.pack('<III', DP_ASPECT_VAL, (DP_IC_LARGE << 16) | (scp_f0 & 0xFFFF), scp_p0)

    ml_blobs = []
    ml_new_cnt = None
    for rec in cfg['menu_recs']:
        mcnt, mptr = u16(rec + 2), u32(rec + 4)
        rows = bytearray(data[off(mptr):off(mptr) + mcnt * 12])
        _, m_f0, m_p0 = struct.unpack_from('<III', rows, 0)
        rows += struct.pack('<III', DP_ASPECT_VAL, (DP_STR_TITLE << 16) | (m_f0 & 0xFFFF), m_p0)
        ml_blobs.append((rec, rows, mcnt + 1))
        ml_new_cnt = mcnt + 1

    rt_base = u32(cfg['rt_ptrs'][1][0])
    cur_n = len(cur_vals)
    old_ids = list(struct.unpack_from(f'<{cur_n}H', data, off(rt_base)))
    new_ids = old_ids + [DP_ASPECT_VAL]
    new_rt = bytearray(struct.pack(f'<{len(new_ids)}H', *new_ids))
    pos = off(rt_base) + cur_n * 2
    for _ in range(4):
        tag = struct.unpack_from('<H', data, pos)[0]
        ws = list(struct.unpack_from(f'<{cur_n}H', data, pos + 2))
        hs = list(struct.unpack_from(f'<{cur_n}H', data, pos + 2 + cur_n * 2))
        pos += 2 + cur_n * 4
        dw, dh = DP_RT_SIZES.get(tag, DP_RT_SIZES[0])
        ws.append(dw)
        hs.append(dh)
        new_rt += struct.pack('<H', tag)
        new_rt += struct.pack(f'<{len(ws)}H', *ws)
        new_rt += struct.pack(f'<{len(hs)}H', *hs)
    new_n = len(new_ids)

    blob = bytearray()
    def add(b, align=4):
        while len(blob) % align:
            blob.append(0xFF)
        o = len(blob)
        blob.extend(b)
        return o

    o_vl = add(new_vals)
    o_rm = add(new_rmap)
    o_sa = add(sr_a_rows)
    o_sb = add(sr_b_rows)
    o_sc = add(scp_rows)
    o_ml = [add(r) for _, r, _ in ml_blobs]
    o_rt = add(new_rt)
    o_ic = [add(bytes.fromhex(ic['hex']), align=8) for ic in icons]

    cur_end2 = u32(cfg['end2'])
    cave2_va = find_free_cave(data, max(cfg['sec2_min'], cur_end2), cfg['sec2_max'], len(blob), align=16)
    data[off(cave2_va):off(cave2_va) + len(blob)] = blob
    new_end2 = max(cur_end2, (cave2_va + len(blob) + 0x0F) & ~0x0F)
    put32(cfg['end2'], new_end2)

    put32(vr + 4, cave2_va + o_vl)
    put16(vr + 12, len(new_vals))
    put32(rr + 8, cave2_va + o_rm)
    put16(rr + 12, len(r_pairs))
    put16(sr + 2, sr_cnt + 1)
    put32(sr + 4, cave2_va + o_sa)
    put32(sr + 8, cave2_va + o_sb)
    put32(cfg['scp_ref_ptr'], cave2_va + o_sc)
    put32(cfg['scp_ref_cnt'], scp_cnt + 1)
    for (rec, _, ncnt), mo in zip(ml_blobs, o_ml):
        put16(rec + 2, ncnt)
        put32(rec + 4, cave2_va + mo)
    ia_rec = cfg['ia_rec']
    put16(ia_rec + 2, ml_new_cnt)
    put32(ia_rec + 8, cave2_va + o_ml[0])

    for a, is_body in cfg['rt_ptrs']:
        put32(a, cave2_va + o_rt + (new_n * 2 if is_body else 0))
    for a, kind in cfg['rt_bytes']:
        data[off(a)] = (2 * (new_n + 1)) if kind == 'stride2' else (new_n if kind == 'count' else (4 * new_n + 2))

    print(f'[diptych] Section 2 cave: 0x{cave2_va:08x} ({len(blob)} B), END2: 0x{cur_end2:08x} -> 0x{new_end2:08x}')
    print(f'[diptych] Image Aspect VR vlist ({len(new_vals)} items): {list(new_vals)}')
    return [cave2_va + o for o in o_ic]


def apply_diptych(data_bytes, target='e14p'):
    cfg = DIPTYCH_TARGETS[target]
    data = bytearray(data_bytes)
    doc, sections, syms = load_prebuilt(cfg)
    base_boot = int(doc['base_boot'], 16)
    base_ext = int(doc['base_ext'], 16)
    boot_sz = len(sections['dp_boot'])
    ext_sz = len(sections['dp_ext'])

    # 1. Verify all hook sites (stock or cleanly chainable) BEFORE mutating anything
    chain_targets = {}
    for hname, (hva, hlen, hstock, next_sym) in cfg['hooks'].items():
        cur = bytes(data[off(hva):off(hva) + hlen])
        if next_sym is None:
            require(cur == hstock, f'{hname} @ {hva:#x} unexpected bytes: {cur.hex()} (expected {hstock.hex()})')
        elif cur == hstock or (hname == 'hook_str' and cur == cfg.get('hook_str_alt')):
            chain_targets[next_sym] = 0
        elif cur[0] == 0xDC and (hlen == 5 or cur[5] == 0xCB):
            rel = struct.unpack_from('<i', cur, 1)[0]
            tgt = (hva + rel) & 0xFFFFFFFF
            require(BASE <= tgt < BASE + len(data), f'{hname} invalid chained target {tgt:#x}')
            chain_targets[next_sym] = tgt
            print(f'[diptych] chaining {hname} @ {hva:#x} -> {tgt:#x}')
        else:
            raise SystemExit(f'ERROR: Unexpected bytes at {hname} @ {hva:#x}: {cur.hex()}')

    # 2. Dynamically allocate free 0xFF caves for .dp_boot (Section 1) and .dp_ext (Section 6)
    cur_end1 = struct.unpack_from('<I', data, off(cfg['end1']))[0]
    boot_va = find_free_cave(data, max(cfg['sec1_min'], cur_end1), cfg['sec1_max'], boot_sz, align=16) \
        if target == 'e143' else None
    if boot_va is None:
        # On E14P try preferred 0x60310b40 first, then any free cave in sec1_min..sec1_max
        if data[off(0x60310b40):off(0x60310b40) + boot_sz] == b'\xff' * boot_sz:
            boot_va = 0x60310b40
        else:
            boot_va = find_free_cave(data, max(cfg['sec1_min'], cur_end1), cfg['sec1_max'], boot_sz, align=16)

    cur_end6 = struct.unpack_from('<I', data, off(cfg['end6']))[0]
    ext_va = find_free_cave(data, max(cfg['sec6_min'], cur_end6), cfg['sec6_max'], ext_sz, align=128)

    new_end1 = max(cur_end1, (boot_va + boot_sz + 0x0F) & ~0x0F)
    new_end6 = max(cur_end6, (ext_va + ext_sz + 0x0F) & ~0x0F)
    require(new_end1 <= cfg['sec1_max'], f'Section 1 overflow: {new_end1:#x}')
    require(new_end6 <= cfg['sec6_max'], f'Section 6 overflow: {new_end6:#x}')

    # 3. Relocate .dp_boot, .dp_ext, and all hook stubs to (boot_va, ext_va)
    sections, syms = relocate_two_section(sections, syms, base_boot, base_ext, boot_va, ext_va, doc['relocs'])
    boot_bin = sections['dp_boot']
    ext_bin = sections['dp_ext']

    for next_sym, tgt in chain_targets.items():
        struct.pack_into('<I', boot_bin, syms[next_sym] - boot_va, tgt)

    # 4. Write caves, update END1/END6, and install hook stubs
    data[off(boot_va):off(boot_va) + boot_sz] = boot_bin
    data[off(ext_va):off(ext_va) + ext_sz] = ext_bin
    if new_end1 != cur_end1:
        struct.pack_into('<I', data, off(cfg['end1']), new_end1)
    struct.pack_into('<I', data, off(cfg['end6']), new_end6)
    print(f'[diptych] .dp_boot 0x{boot_va:08x}..0x{boot_va+boot_sz:08x} ({boot_sz} B), END1: 0x{cur_end1:08x} -> 0x{new_end1:08x}')
    print(f'[diptych] .dp_ext  0x{ext_va:08x}..0x{ext_va+ext_sz:08x} ({ext_sz} B), END6: 0x{cur_end6:08x} -> 0x{new_end6:08x}')

    for hname, (hva, hlen, _, _) in cfg['hooks'].items():
        stub = sections[hname]
        require(len(stub) == hlen, f'{hname} stub length mismatch: {len(stub)} vs {hlen}')
        data[off(hva):off(hva) + hlen] = stub

    # 5. Wrap 7 gc269_sites (stock inline OR already wrapped by crop-modes cr_gc269)
    dp_gc269_va = syms['dp_gc269']
    orig_gc269 = 0
    stock_gc = 0
    for site in cfg['gc269_sites']:
        b = bytes(data[off(site):off(site) + 15])
        if b[:6] == b'\xf0\x08\x3d\xf8\x2a\x0c' and b[6] == 0x21 and b[8:13] == b'\x2c\x0d\x01\xf0\xf2':
            a1_insn = b[2:3] + b[6:8]
            call_va = site + 3
            patch = a1_insn + b'\xdd' + struct.pack('<i', dp_gc269_va - call_va) + b'\x00\x0c\xcb\xcb\xcb'
            data[off(site):off(site) + len(patch)] = patch
            stock_gc += 1
        elif b[:8] == b'\xf0\x08\x2c\x0d\x01\xf8\x2a\x0c' and b[8] == 0x25 and b[11:15] == b'\xf1\x6d\xf0\xf2':
            a1_insn = b[8:13]
            call_va = site + 5
            patch = a1_insn + b'\xdd' + struct.pack('<i', dp_gc269_va - call_va) + b'\x00\x0c\xcb\xcb\xcb'
            data[off(site):off(site) + len(patch)] = patch
            stock_gc += 1
        else:
            win = b[:10]
            dd_idx = win.find(b'\xdd')
            require(dd_idx != -1, f'Unexpected gc269_site @ {site:#x}: {b.hex()}')
            c_va = site + dd_idx
            old_rel = struct.unpack_from('<i', data, off(c_va) + 1)[0]
            tgt = (c_va + old_rel) & 0xFFFFFFFF
            if orig_gc269 == 0:
                orig_gc269 = tgt
            else:
                require(orig_gc269 == tgt, f'Inconsistent gc269 target @ {c_va:#x}: {tgt:#x} vs {orig_gc269:#x}')
            struct.pack_into('<i', data, off(c_va) + 1, dp_gc269_va - c_va)
    struct.pack_into('<I', data, off(syms['dp_gc269_next']), orig_gc269)
    print(f'[diptych] wrapped {len(cfg["gc269_sites"])} gc269_sites (stock={stock_gc}, chain={orig_gc269:#x})')

    # 6. Wrap 7 extra AF/Touch-AF gc269 sites -> dp_gc269
    for va, expect, prefix in cfg['extra_gc269_sites']:
        got = bytes(data[off(va):off(va) + len(expect)])
        require(got == expect, f'EXTRA_GC269 mismatch @ {va:#x}: got {got.hex()}, expected {expect.hex()}')
        call_va = va + len(prefix)
        pad = len(expect) - len(prefix) - 7
        require(pad >= 0, f'EXTRA_GC269 pad < 0 @ {va:#x}')
        data[off(va):off(va) + len(expect)] = prefix + b'\xdd' + struct.pack('<i', dp_gc269_va - call_va) + b'\x00\x0c' + b'\xcb' * pad

    # 7. Patch Touch-AF coordinate-scaling jump table slot 8 -> 4:3 handler
    jt_va, jt_r1_exp, jt_r8_exp = cfg['jt_touch_scale']
    jt_r1 = struct.unpack_from('<I', data, off(jt_va) + 4)[0]
    jt_r8 = struct.unpack_from('<I', data, off(jt_va) + 32)[0]
    require(jt_r1 == jt_r1_exp and jt_r8 == jt_r8_exp, f'Unexpected JT {jt_va:#x}: r1={jt_r1:#x}, r8={jt_r8:#x}')
    struct.pack_into('<I', data, off(jt_va) + 32, jt_r1_exp)

    # 8. Redirect frame_site, label_sites, and shooting-GUI gv_sites (chaining cr_gv* OR stock gv_fn)
    def redirect_gv(sites, sym_to, next_sym, tag):
        dst_va = syms[sym_to]
        prev = 0
        for a in sites:
            require(bytes(data[off(a):off(a) + 3]) == b'\x2c\x0d\x01', f'{tag} expected mov 269,d0 @ {a:#x}')
            c = next((c for c in range(a + 3, a + 12) if data[off(c)] == 0xDD), None)
            require(c is not None and bytes(data[off(c) + 5:off(c) + 7]) == b'\xf0\x1c', f'{tag} call mismatch @ {a:#x}')
            old_rel = struct.unpack_from('<i', data, off(c) + 1)[0]
            tgt = (c + old_rel) & 0xFFFFFFFF
            if prev == 0:
                prev = tgt
            else:
                require(prev == tgt, f'{tag} inconsistent target @ {c:#x}: {tgt:#x} vs {prev:#x}')
            struct.pack_into('<i', data, off(c) + 1, dst_va - c)
        struct.pack_into('<I', data, off(syms[next_sym]), prev)
        print(f'[diptych] redirected {len(sites)} {tag}: {prev:#x} -> {dst_va:#x}')

    redirect_gv((cfg['frame_site'],), 'dp_gvf', 'dp_gvf_next', 'frame_site')
    redirect_gv(cfg['label_sites'], 'dp_gvl', 'dp_gvl_next', 'label_sites')
    redirect_gv(cfg['gv_sites'], 'dp_gv', 'dp_gv_next', 'gv_sites')

    # 9. Promote row 8 (7:5 -> 4:3), fill safe rows & sweep zero row[8], expand menus + 3 icons
    patch_row8_full43(data, cfg)
    patch_safe_rows_and_sweep(data, cfg)
    icons_path = find_asset('diptych_icons.json')
    with open(icons_path, 'r', encoding='utf-8') as f:
        icons = json.load(f)
    ic_vas = patch_aspect_menu(data, cfg, icons)
    for k, (ic, pay_va) in enumerate(zip(icons, ic_vas)):
        require(pay_va % 8 == 0, f'Icon {k} misaligned: {pay_va:#x}')
        d_va = syms[f'dp_d{k}']
        st_len = len(bytes.fromhex(ic['hex']))
        struct.pack_into(
            '<6H3I', data, off(d_va),
            14, ic['w'], ic['h'], 8, 0, 0, st_len, pay_va + 0x40000000, 0,
        )

    print(f'[diptych] applied Half-Frame Diptych Mod v5.8 ({target})')
    return bytes(data)


def main(src_path=None, dst_path=None, target='e14p'):
    if src_path is None:
        ap = argparse.ArgumentParser(description='Apply OM-1 Half-Frame Diptych Mod v5.8 to a descrambled main block.')
        ap.add_argument('--target', choices=('e14p', 'e143'), required=True)
        ap.add_argument('--base', required=True)
        ap.add_argument('--out', required=True)
        a = ap.parse_args()
        src_path, dst_path, target = a.base, a.out, a.target
    with open(src_path, 'rb') as f:
        raw = f.read()
    patched = apply_diptych(raw, target)
    with open(dst_path, 'wb') as f:
        f.write(patched)
    return dst_path


if __name__ == '__main__':
    main()
