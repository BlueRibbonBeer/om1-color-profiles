#!/usr/bin/env python3
"""Crop Modes (5:4, XPan 65:24, 21:9) with live-view frame lines & strip-fitted grids
for OM-1 (E14P / OM-1 II ported base and E143 / Stock OM-1 v1.9 + compatible derivatives).

Pure Python 3.8+ standard library only (zero external compiler required at patch time).
Uses GNU binutils prebuilt ELF artifacts + relocations (prebuilt.json / prebuilt_e143.json)
with automatic Section 1 code-cave allocation and Section 1/2 GUI-data-cave allocation.
"""
import argparse
import json
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = 0x60021020
RATIO = {6: 24 / 65, 7: 9 / 21}
CODE = {6: (24 << 8) | 65, 7: (9 << 8) | 21}

CR_IC0 = 0x7FC4
CR_ST0 = 0x7F68

# Frame-line style rectangles (table FT: 24 x 20B, styles 8..31)
# Rear LCD OSD 900x600: XPan 26, 21:9 27, 5:4 29
# EVF OSD 800x600:      XPan 30, 21:9 31, 5:4 22
CR_FRAMES = {
    26: (-1, 134, 900, 465),
    27: (-1, 107, 900, 492),
    29: (75, -1, 825, 600),
    30: (-1, 152, 800, 447),
    31: (-1, 129, 800, 470),
    22: (25, -1, 775, 600),
}

CROP_TARGETS = {
    'e14p': {
        'prebuilt': 'prebuilt.json',
        'end1': 0x60045f05, 'sec1_min': 0x6030d000, 'sec1_max': 0x6034d000,
        'end2': 0x60045f0d, 'sec2_min': 0x606f7000, 'sec2_max': 0x60710000,
        'vr': 0x606008a0, 'vlist': 0x605fbac6,
        'rr': 0x605c22fc, 'rmap': 0x605c2254,
        'sr': 0x61528dc0, 'sr_a': 0x61527464, 'sr_b': 0x615274a0,
        'scp_list': 0x61516428, 'scp_ref_ptr': 0x61517938, 'scp_ref_cnt': 0x6151793c,
        'scp_pics': (472, 471, 473, 475, 2421),
        'menu_lists': (
            (0x614f0400, 0x614eda24),
            (0x6154c15c, 0x61549b78),
            (0x6155b1d8, 0x6155aaf8),
        ),
        'menu_strs': (292, 291, 293, 1786, 295, 3261),
        'ia_rec': 0x6153e8e0, 'ia_title': 0x6153e878, 'ia_list': 0x6153e880,
        'ia_sz_rec': 0x6153e8f0,
        'rt': 0x615c315c,
        'rt_ptrs': ((0x6128b193, 10), (0x6128b1a6, 0), (0x6128b1db, 10)),
        'rt_bytes': (
            (0x6128b1ba, 12, 18), (0x6128b1c9, 5, 8), (0x6128b1cf, 22, 34),
            (0x6128b1d6, 22, 34), (0x6128b1ee, 12, 18),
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
        'raw_af_jt': (0x606c523c, 0x60548f13, 0x60548eba, 0x60548ee3),
        'wide_jt': (0x60e81fc0, 0x60bfd0a1, 0x60bfd086, 0x60bfd091),
        'sw6': (
            (0x60e828d8, 0x60c03be4, 0x60c03be9, 'cr_os6', 'cr_os7'),
            (0x60e82904, 0x60c03df4, 0x60c03df9, 'cr_fz6', 'cr_fz7'),
            (0x60e82930, 0x60c04017, 0x60c0401c, 'cr_ta6', 'cr_ta7'),
            (0x60e84840, 0x60c0d45c, 0x60c0d461, 'cr_sa6', 'cr_sa7'),
            (0x60e8d7d4, 0x60c1a495, 0x60c1a49a, 'cr_sb6', 'cr_sb7'),
            (0x60e8dd94, 0x60c1c382, 0x60c1c387, 'cr_sc6', 'cr_sc7'),
            (0x60e9fa18, 0x60c5a346, 0x60c5a34b, 'cr_pb6', 'cr_pb7'),
        ),
        # lr jump table starts at 0x60e752a4 (id - 1): +20 is id 6, +24 is id 7 (or 0x60e752a0 + 24/+28)
        'lr': (0x60e752a0, 0x60be6de6, 0x60be6dee),
        'oa': (0x60e828ac, 0x60c03a80, 0x60c03a88),
        'disp_areas': (
            (0x602db8b2, (900, 600)),
            (0x602db8e6, (1596, 1064)),
            (0x602db91a, (1600, 1200)),
        ),
        'af_grids': (
            (0x60a35436, (39, 27), (39, 19)),
            (0x60a35462, (19, 13), (19, 9)),
        ),
        'frame_boxes': (
            (0x6060d928, 320, (20, 300, 0, 240), (16, 304, 0, 240)),
            (0x6060d9d8, 360, (40, 340, 0, 240), (36, 324, 0, 240)),
            (0x6060d980, 426, (73, 353, 0, 240), (69, 357, 0, 240)),
            (0x6060da30, 448, (84, 366, 0, 240), (80, 370, 0, 240)),
        ),
        'ft': 0x6036dc74,
        'evf12_ft': (
            0x6036e578, 0x6116f881, 0x6116f89b, 0x61156ab9,
            ((33, 125, 5, 1474, 1083), (34, 2, 249, 1597, 839), (35, 2, 202, 1597, 886)),
        ),
        'gv_fn': 0x610f1346,
        'gv_sites': (
            0x611c6f21, 0x6121da72, 0x61220c04, 0x61220d3f, 0x61223692, 0x61223aff, 0x61223d70, 0x61223ebc,
            0x61224073, 0x6122451b, 0x61224a4b, 0x61224cd9, 0x61224ed2, 0x6122645e, 0x61229dd8, 0x61229f70,
        ),
        'label_sites': (0x611c6f21, 0x61220c04, 0x61220d3f),
        'frame_site': 0x61223aff,
        'bg_sites': (0x611bb5d1, 0x611d35fc, 0x611d9e04, 0x6122379e),
        'gc269_sites': (
            0x6116fd2c, 0x6118c972, 0x6118dfef, 0x6118f311,
            0x611ba7d4, 0x611baf4b, 0x611d1547,
        ),
        'sx_call': (0x60b7c766, bytes.fromhex('dde9d40200f044')),
        'hooks': {
            'hook_crs': (0x60061204, bytes.fromhex('470c93cd79fd0000')),
            'hook_crb': (0x6006128f, bytes.fromhex('fccf80d273a3')),
            'hook_ic':  (0x610e9069, bytes.fromhex('811da500c906')),
            'hook_str': (0x610e90fe, bytes.fromhex('82cd16000000')),
            'hook_gx':  (0x610e9a6e, bytes.fromhex('831f8ef8ca08')),
            'hook_si':  (0x6121bbde, bytes.fromhex('fcdc300ccf62')),
            'hook_crg': (0x611bb3eb, bytes.fromhex('5c0870f85309')),
            'hook_crh': (0x60db93d1, bytes.fromhex('cff0fafe00ff')),
            'hook_crk': (0x61106fbf, bytes.fromhex('fab61c0b904e')),
            'hook_crq': (0x60c6fc40, bytes.fromhex('839f394f00')),
            'hook_crr': (0x61106f6f, bytes.fromhex('fab4f403fab5f803')),
            'hook_cz1': (0x60c0439e, bytes.fromhex('cdbbf18010')),
            'hook_cz2': (0x60c02eac, bytes.fromhex('cdad068010')),
            'hook_cz3': (0x611e7aab, bytes.fromhex('fcd1f0e85361')),
            'hook_blk': (0x611b7fe6, bytes.fromhex('4c2144a7d4')),
        },
    },
    'e143': {
        'prebuilt': 'prebuilt_e143.json',
        'end1': 0x60045e3a, 'sec1_min': 0x602f5000, 'sec1_max': 0x6034d000,
        'end2': 0x60045e42, 'sec2_min': 0x60714eb4, 'sec2_max': 0x60750800,
        'vr': 0x60618288, 'vlist': 0x60613544,
        'rr': 0x605dbb00, 'rmap': 0x605dba58,
        'sr': 0x61509580, 'sr_a': 0x61507bd0, 'sr_b': 0x61507c0c,
        'scp_list': 0x614f7378, 'scp_ref_ptr': 0x614f8810, 'scp_ref_cnt': 0x614f8814,
        'scp_pics': (472, 471, 473, 475, 2421),
        'menu_lists': (
            (0x614d0a94, 0x614ce100),
            (0x6152b97c, 0x61529380),
            (0x6153a3ec, 0x61539d30),
        ),
        'menu_strs': (292, 291, 293, 1786, 295, 3261),
        'ia_rec': 0x6151ee30, 'ia_title': 0x6151edc8, 'ia_list': 0x6151edd0,
        'ia_sz_rec': 0x6151ee40,
        'rt': 0x615a145c,
        'rt_ptrs': ((0x61278a30, 10), (0x61278a43, 0), (0x61278a78, 10)),
        'rt_bytes': (
            (0x61278a57, 12, 18), (0x61278a66, 5, 8), (0x61278a6c, 22, 34),
            (0x61278a73, 22, 34), (0x61278a8b, 12, 18),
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
        'raw_af_jt': (0x606e0360, 0x6056ae1b, 0x6056adc2, 0x6056adeb),
        'wide_jt': (0x60e6e6c4, 0x60bedb83, 0x60bedb68, 0x60bedb73),
        'sw6': (
            (0x60e6efdc, 0x60bf4600, 0x60bf4605, 'cr_os6', 'cr_os7'),
            (0x60e6f008, 0x60bf4810, 0x60bf4815, 'cr_fz6', 'cr_fz7'),
            (0x60e6f034, 0x60bf4a33, 0x60bf4a38, 'cr_ta6', 'cr_ta7'),
            (0x60e713e0, 0x60bfdd32, 0x60bfdd37, 'cr_sa6', 'cr_sa7'),
            (0x60e7a92c, 0x60c0cab2, 0x60c0cab7, 'cr_sb6', 'cr_sb7'),
            (0x60e7aeec, 0x60c0e99f, 0x60c0e9a4, 'cr_sc6', 'cr_sc7'),
            (0x60e8cc4c, 0x60c4cb11, 0x60c4cb16, 'cr_pb6', 'cr_pb7'),
        ),
        'lr': (0x60e61a98, 0x60bd7a9d, 0x60bd7aa5),
        'oa': (0x60e6efb0, 0x60bf44a3, 0x60bf44ab),
        'disp_areas': (
            (0x602c4606, (900, 600)),
            (0x602c463a, (1596, 1064)),
            (0x602c466e, (1600, 1200)),
        ),
        'af_grids': (
            (0x60a1df96, (39, 27), (39, 19)),
            (0x60a1dfc2, (19, 13), (19, 9)),
        ),
        'frame_boxes': (
            (0x60624ff8, 320, (20, 300, 0, 240), (16, 304, 0, 240)),
            (0x606250a8, 360, (40, 340, 0, 240), (36, 324, 0, 240)),
            (0x60625050, 426, (73, 353, 0, 240), (69, 357, 0, 240)),
            (0x60625100, 448, (84, 366, 0, 240), (80, 370, 0, 240)),
        ),
        'ft': 0x6036ed74,
        'evf12_ft': (
            0x6036f638, 0x611611b5, 0x611611cf, 0x61148902,
            ((33, 125, 4, 1473, 1082), (34, 2, 248, 1596, 838), (35, 2, 201, 1596, 885)),
        ),
        'gv_fn': 0x610e42e1,
        'gv_sites': (
            0x611b7db5, 0x6121045e, 0x61210593, 0x61212ba0, 0x61213006, 0x61213277, 0x612133c3, 0x61213573,
            0x61213a12, 0x61213f1b, 0x61214198, 0x61214384, 0x612158df, 0x612190c3, 0x6121925b,
        ),
        'label_sites': (0x611b7db5, 0x6121045e, 0x61210593),
        'frame_site': 0x61213006,
        'bg_sites': (0x611ac9ab, 0x611c4940, 0x611cb335, 0x61212cac),
        'gc269_sites': (
            0x61161660, 0x6117dbb5, 0x6117f232, 0x61180554,
            0x611abbae, 0x611ac325, 0x611c272f,
        ),
        'sx_call': (0x60b70414, bytes.fromhex('dd80ca0200f044')),
        'hooks': {
            'hook_crs': (0x600605fd, bytes.fromhex('470c93cd79fd0000')),
            'hook_crb': (0x60060688, bytes.fromhex('fccf80d273a3')),
            'hook_ic':  (0x610dc004, bytes.fromhex('811da500c906')),
            'hook_str': (0x610dc099, bytes.fromhex('82cd16000000')),
            'hook_gx':  (0x610dca09, bytes.fromhex('831f8ef8ca08')),
            'hook_si':  (0x6120bc18, bytes.fromhex('fcdc9086c962')),
            'hook_crg': (0x611ac7c5, bytes.fromhex('5c0870f85309')),
            'hook_crh': (0x60da8289, bytes.fromhex('cff0fafe00ff')),
            'hook_crk': (0x610f9c4f, bytes.fromhex('fab6180b904e')),
            'hook_crq': (0x60c6235c, bytes.fromhex('839f354f00')),
            'hook_crr': (0x610f9bff, bytes.fromhex('fab4f403fab5f803')),
            'hook_cz1': (0x60bf4dab, bytes.fromhex('cdd3f18010')),
            'hook_cz2': (0x60bf38d4, bytes.fromhex('cdaa068010')),
            'hook_cz3': (0x611d9009, bytes.fromhex('fcd140ee5161')),
            'hook_blk': (0x611a93c0, bytes.fromhex('4c2144a7d4')),
        },
    },
}


def off(a):
    return a - BASE


def h16(w, ratio):
    return int(round(w * ratio / 16)) * 16


def find_free_cave(data, size, ranges, align=16):
    """Find a contiguous 0xFF cave in the ordered list of (lo, hi) address ranges."""
    for lo, hi in ranges:
        s0 = lo - BASE
        e0 = hi - BASE
        pos = s0
        while pos + size <= e0:
            rem = (BASE + pos) % align
            if rem:
                pos += align - rem
            if pos + size > e0:
                break
            chunk = data[pos:pos + size]
            if chunk == b'\xff' * size:
                return BASE + pos
            # skip past the last non-FF byte in chunk
            last_nz = max(i for i, b in enumerate(chunk) if b != 0xFF)
            pos += last_nz + 1
    raise SystemExit(f'ERROR: No free 0xFF cave of {size} bytes in {[tuple(map(hex, r)) for r in ranges]}')


def load_prebuilt(cfg):
    path = os.path.join(HERE, cfg['prebuilt'])
    with open(path, 'r', encoding='utf-8') as f:
        doc = json.load(f)
    sections = {k: bytearray(bytes.fromhex(v)) for k, v in doc['sections'].items()}
    syms = {k: int(v, 16) for k, v in doc['symbols'].items()}
    base_cave = int(doc['base_cave'], 16)
    relocs = doc['relocs']
    return sections, syms, base_cave, relocs


def relocate_artifacts(sections, syms, base_cave, new_cave, relocs):
    delta = new_cave - base_cave
    if delta == 0:
        return sections, syms
    assert delta % 16 == 0, f'Unaligned relocation delta: 0x{delta:x}'
    text_end = base_cave + len(sections['text'])
    for sec, roff, sign in relocs:
        buf = sections[sec]
        val = struct.unpack_from('<I', buf, roff)[0]
        val = (val + sign * delta) & 0xFFFFFFFF
        struct.pack_into('<I', buf, roff, val)
    new_syms = {}
    for k, v in syms.items():
        new_syms[k] = (v + delta) if (base_cave <= v < text_end) else v
    return sections, new_syms


def build_size_records(data, cfg):
    """Generate 3 x 266B Image Aspect screen records (5:4, XPan, 21:9) from patched W0/H0."""
    T = cfg['ia_sz_rec']
    recs = [bytes(data[off(T) + 266 * k:off(T) + 266 * (k + 1)]) for k in range(5)]
    ids = [struct.unpack_from('<H', r)[0] for r in recs]
    assert ids == [1, 3, 2, 4, 9], ids
    txt = lambda r, i: r[2 + 24 * i:26 + 24 * i].decode('utf-16-le').split('\0')[0]
    row = lambda base, i: struct.unpack_from('<24H', data, off(base) + 48 * (i - 1))
    W0, H0 = cfg['w0'], cfg['h0']
    w1, h1 = row(W0, 1), row(H0, 1)
    RAW = (0, 6, 7)
    cls = {}
    for k in range(11):
        if k not in RAW:
            w, h = map(int, txt(recs[0], k).split('x'))
            cls[k] = next(c for c in range(24) if (w1[c], h1[c]) == (w, h))
    # Verify method on all 5 stock records first
    for r, i in zip(recs, ids):
        wi, hi = row(W0, i), row(H0, i)
        for k in range(11):
            want = txt(recs[0], k) if k in RAW else f'{wi[cls[k]]}x{hi[cls[k]]}'
            assert txt(r, k) == want, (i, k, txt(r, k), want)
    out = bytearray()
    for i in (5, 6, 7):
        wi, hi = row(W0, i), row(H0, i)
        out += struct.pack('<H', i)
        for k in range(11):
            s = txt(recs[0], k) if k in RAW else f'{wi[cls[k]]}x{hi[cls[k]]}'
            assert k in RAW or (wi[cls[k]] and hi[cls[k]]), (i, k)
            b = s.encode('utf-16-le')
            assert len(b) <= 22, s
            out += b + bytes(24 - len(b))
    assert len(out) == 3 * 266
    return bytes(out)


def apply_crop_modes(data_bytes, target):
    """Apply Crop Modes (5:4, XPan 65:24, 21:9) + live-view frame lines & strip-fitted grids."""
    cfg = CROP_TARGETS[target]
    data = bytearray(data_bytes)

    with open(os.path.join(HERE, 'crop_icons.json'), 'r', encoding='utf-8') as f:
        icons = json.load(f)
    assert len(icons) == 9

    def u16(a):
        return struct.unpack_from('<H', data, off(a))[0]

    def u32(a):
        return struct.unpack_from('<I', data, off(a))[0]

    def put16(a, v):
        struct.pack_into('<H', data, off(a), v)

    def put32(a, v):
        struct.pack_into('<I', data, off(a), v)

    def patch_exact(addr, expect, new_bytes, name):
        got = bytes(data[off(addr):off(addr) + len(expect)])
        if got != expect:
            raise SystemExit(
                f'ERROR: Stock byte mismatch at {name} (0x{addr:08x}): '
                f'got {got.hex()}, expected {expect.hex()}'
            )
        assert len(new_bytes) == len(expect), f'length mismatch at {name}'
        data[off(addr):off(addr) + len(new_bytes)] = new_bytes

    # Guard: check VR and all 15 hook sites BEFORE modifying anything
    VR = cfg['vr']
    if (u16(VR), u32(VR + 4), u16(VR + 12)) != (269, cfg['vlist'], 5):
        raise SystemExit(f'ERROR: Crop modes already patched or unexpected VR at 0x{VR:08x}')
    assert bytes(data[off(cfg['vlist']):off(cfg['vlist']) + 5]) == bytes([1, 3, 2, 4, 9])

    str_chain_target = 0
    for hname, (haddr, hexpect) in cfg['hooks'].items():
        got = bytes(data[off(haddr):off(haddr) + len(hexpect)])
        if got != hexpect:
            if hname == 'hook_str' and len(got) == 6 and got[0] == 0xDC and got[5] == 0xCB:
                rel = struct.unpack_from('<i', got, 1)[0]
                str_chain_target = (haddr + rel) & 0xFFFFFFFF
                if not (BASE <= str_chain_target < BASE + len(data)):
                    raise SystemExit(f'ERROR: Invalid existing hook_str target 0x{str_chain_target:08x}')
                print(f'[crop] chaining existing hook_str -> 0x{str_chain_target:08x}')
                continue
            raise SystemExit(
                f'ERROR: Hook anchor mismatch at {hname} (0x{haddr:08x}): '
                f'got {got.hex()}, expected {hexpect.hex()}'
            )
    sx_addr, sx_exp = cfg['sx_call']
    if bytes(data[off(sx_addr):off(sx_addr) + len(sx_exp)]) != sx_exp:
        raise SystemExit(f'ERROR: sx_call anchor mismatch at 0x{sx_addr:08x}')

    # 1. Photo size tables (rows 6=XPan 65:24, 7=21:9; row 5=5:4 is already native)
    W0, H0 = cfg['w0'], cfg['h0']
    row = lambda base, i: list(struct.unpack_from('<24H', data, off(base) + 48 * (i - 1)))
    assert row(W0, 6)[0] == 4544 and row(H0, 6)[0] == 3888
    assert row(W0, 7)[0] == 4672 and row(H0, 7)[0] == 3888
    w1, w3 = row(W0, 1), row(W0, 3)
    for i in (6, 7):
        ws, hs = row(W0, i), row(H0, i)
        for c in range(24):
            if ws[c]:
                ws[c] = max(w1[c], w3[c])
                hs[c] = h16(ws[c], RATIO[i])
        struct.pack_into('<24H', data, off(W0) + 48 * (i - 1), *ws)
        struct.pack_into('<24H', data, off(H0) + 48 * (i - 1), *hs)

    # Recorded-size lists
    NREC = cfg['nrec']
    assert u32(cfg['rec_table'] + 8 * NREC) == 0
    for k in range(NREC):
        lst = u32(cfg['rec_table'] + 8 * k)
        ents, a = [], lst
        while u32(a) != 128:
            ents.append(a)
            a += 12
            assert len(ents) <= 12
        by = {u32(e): e for e in ents}
        if 6 not in by:
            continue
        wmax = max(u32(by[1] + 4), u32(by[3] + 4))
        for i in (6, 7):
            if u32(by[i] + 4):
                put32(by[i] + 4, wmax)
                put32(by[i] + 8, h16(wmax, RATIO[i]))

    # Main {w, h, code} and {id, 0, w, h}
    T = cfg['whc_main']
    assert struct.unpack_from('<3H', data, off(T) + 36) == (4544, 3888, 0x607)
    assert struct.unpack_from('<3H', data, off(T) + 42) == (4672, 3888, 0x506)
    struct.pack_into('<3H', data, off(T) + 36, 5184, h16(5184, RATIO[6]), CODE[6])
    struct.pack_into('<3H', data, off(T) + 42, 5184, h16(5184, RATIO[7]), CODE[7])

    T2 = cfg['idwh_main']
    assert struct.unpack_from('<4H', data, off(T2) + 40) == (6, 0, 4544, 3888)
    assert struct.unpack_from('<4H', data, off(T2) + 48) == (7, 0, 4672, 3888)
    struct.pack_into('<4H', data, off(T2) + 40, 6, 0, 5184, h16(5184, RATIO[6]))
    struct.pack_into('<4H', data, off(T2) + 48, 7, 0, 5184, h16(5184, RATIO[7]))

    # All other per-ratio size tables (12 WH4, 4 WHC6, 13 IDWH8, 2-3 SPLIT9)
    RATIOS_9 = (4 / 3, 3 / 2, 16 / 9, 1.0, 5 / 4, 7 / 6, 6 / 5, 7 / 5, 3 / 4)
    for t, stride, wo in (
        [(t, 4, 0) for t in cfg['wh4']]
        + [(t, 6, 0) for t in cfg['whc6']]
        + [(t, 8, 4) for t in cfg['idwh8']]
    ):
        if t == T + 6 or t == T2:
            continue  # already updated above
        rows = [struct.unpack_from('<2H', data, off(t) + stride * k + wo) for k in range(9)]
        for k, r in enumerate(RATIOS_9):
            w, h = rows[k]
            assert h and abs(w / h - r) < 0.03 * r, (hex(t), k + 1, w, h)
        if stride == 8:
            assert [u16(t + 8 * k) for k in range(9)] == list(range(1, 10)), hex(t)
        wmax = max(rows[0][0], rows[2][0])
        for i in (6, 7):
            a = t + stride * (i - 1) + wo
            put16(a, wmax)
            put16(a + 2, h16(wmax, RATIO[i]))
            if stride == 6:
                assert u16(a + 4) == {6: 0x607, 7: 0x506}[i], hex(t)
                put16(a + 4, CODE[i])

    for t in cfg['split9']:
        W = list(struct.unpack_from('<9H', data, off(t)))
        H = list(struct.unpack_from('<9H', data, off(t) + 18))
        assert abs(W[5] / H[5] - 7 / 6) < 0.03 and abs(W[6] / H[6] - 6 / 5) < 0.03, hex(t)
        wmax = max(W[0], W[2])
        for i in (6, 7):
            W[i - 1] = wmax
            H[i - 1] = h16(wmax, RATIO[i])
        struct.pack_into('<9H', data, off(t), *W)
        struct.pack_into('<9H', data, off(t) + 18, *H)

    # RAW AspectFrame jump table (ids 6 & 7 -> width-limited case)
    jt, c1, c2, c4 = cfg['raw_af_jt']
    assert [u32(jt + 4 * k) for k in range(9)] == [c1, c2, c2, c4, c4, c4, c4, c2, c4]
    put32(jt + 4 * 5, c2)
    put32(jt + 4 * 6, c2)

    # Build 3 x 266B Image Aspect screen size records from updated W0/H0
    sz_recs = build_size_records(data, cfg)

    # Build GUI data blob:
    #   [cr_stra 96B, cr_strb 96B, cr_lst 96B, cr_ml0 108B, cr_ml1 108B, cr_ml2 108B,
    #    cr_rtab 390B (pad->392), cr_szr_tab 798B (pad->800), 9 x 8B-aligned icon payloads]
    SR = cfg['sr']
    assert (u16(SR), u16(SR + 2), u32(SR + 4), u32(SR + 8)) == (269, 5, cfg['sr_a'], cfg['sr_b'])
    sr_blobs = []
    for src in (cfg['sr_a'], cfg['sr_b']):
        ents = [bytearray(data[off(src) + 12 * i:off(src) + 12 * i + 12]) for i in range(5)]
        assert [struct.unpack_from('<I', e)[0] for e in ents] == [1, 3, 2, 4, 9]
        for k, v in enumerate((5, 6, 7)):
            e = bytearray(ents[0])
            struct.pack_into('<IHH', e, 0, v, 3, CR_IC0 + k)
            ents.append(e)
        sr_blobs.append(b''.join(ents))

    assert u32(cfg['scp_ref_ptr']) == cfg['scp_list'] and u32(cfg['scp_ref_cnt']) == 5
    ents = [bytearray(data[off(cfg['scp_list']) + 12 * i:off(cfg['scp_list']) + 12 * i + 12]) for i in range(5)]
    assert [struct.unpack_from('<IHH', e)[2] for e in ents] == list(cfg['scp_pics'])
    for k, v in enumerate((5, 6, 7)):
        e = bytearray(ents[0])
        struct.pack_into('<IHH', e, 0, v, 3, CR_IC0 + k)
        ents.append(e)
    scp_lst_blob = b''.join(ents)

    ml_blobs = []
    for rec, lst in cfg['menu_lists']:
        assert (u16(rec), u16(rec + 2), u32(rec + 4)) == (269, 6, lst), hex(rec)
        ents = [bytearray(data[off(lst) + 12 * i:off(lst) + 12 * i + 12]) for i in range(6)]
        assert [struct.unpack_from('<IHH', e)[2] for e in ents] == list(cfg['menu_strs'])
        for k, v in enumerate((5, 6, 7)):
            e = bytearray(ents[0])
            struct.pack_into('<IHH', e, 0, v, 4, CR_ST0 + k)
            ents.append(e)
        ml_blobs.append(b''.join(ents))

    # Size text table (RT -> 8 columns)
    RT = cfg['rt']
    assert struct.unpack_from('<5H', data, off(RT)) == (1, 3, 2, 4, 9)
    lists = []
    for k in range(NREC):
        a, e = u32(cfg['rec_table'] + 8 * k), {}
        while u32(a) != 128:
            e[u32(a)] = (u32(a + 4), u32(a + 8))
            a += 12
        lists.append(e)
    rt_rows = []
    for r in range(11):
        key, *wh = struct.unpack_from('<11H', data, off(RT) + 10 + 22 * r)
        w, h = wh[:5], wh[5:]
        hit = [e for e in lists if e.get(1) == (w[0], h[0]) and e.get(3) == (w[1], h[1]) and 5 in e]
        assert hit, (key, w, h)
        ext = [hit[0][i] for i in (5, 6, 7)]
        rt_rows.append(struct.pack('<17H', key, *w, *[x for x, _ in ext], *h, *[y for _, y in ext]))
    rtab_blob = struct.pack('<8H', 1, 3, 2, 4, 9, 5, 6, 7) + b''.join(rt_rows)
    assert len(rtab_blob) == 16 + 11 * 34

    # Pack gui_data blob with exact alignments
    gui_blob = bytearray()
    gui_offs = {}

    def append_gui(name, blob, align=4):
        while len(gui_blob) % align:
            gui_blob.append(0)
        gui_offs[name] = len(gui_blob)
        gui_blob.extend(blob)

    evf12_tbl, evf12_ptr_site, evf12_cnt_site, evf12_vis_site, evf12_extra = cfg['evf12_ft']
    assert u32(evf12_ptr_site) == evf12_tbl, f'evf12 ptr mismatch at 0x{evf12_ptr_site:08x}'
    assert data[off(evf12_cnt_site)] == 6, f'evf12 cnt mismatch at 0x{evf12_cnt_site:08x}'
    evf12_blob = bytearray(data[off(evf12_tbl):off(evf12_tbl) + 60])
    assert [struct.unpack_from('<H', evf12_blob, 10 * i)[0] for i in range(6)] == [2, 3, 4, 5, 6, 7]
    for st_id, x1, y1, x2, y2 in evf12_extra:
        evf12_blob.extend(struct.pack('<H4h', st_id, x1, y1, x2, y2))

    append_gui('cr_stra', sr_blobs[0], 4)
    append_gui('cr_strb', sr_blobs[1], 4)
    append_gui('cr_lst', scp_lst_blob, 4)
    for k, b in enumerate(ml_blobs):
        append_gui(f'cr_ml{k}', b, 4)
    append_gui('cr_rtab', rtab_blob, 4)
    append_gui('cr_szr_tab', sz_recs, 4)
    append_gui('cr_evf12_ft', evf12_blob, 4)
    for k, ic in enumerate(icons):
        append_gui(f'cr_pay{k}', bytes.fromhex(ic['hex']), 8)
    while len(gui_blob) % 8:
        gui_blob.append(0)

    # 2. Allocate .text cave in Section 1 ONLY (ensures section-order safety for Sec 0/2/6/7!)
    sections, syms, base_cave, relocs = load_prebuilt(cfg)
    text_len = len(sections['text'])
    text_cave = find_free_cave(
        data, text_len,
        [(cfg['sec1_min'], cfg['sec1_max'])],
        align=16,
    )
    sections, sy = relocate_artifacts(sections, syms, base_cave, text_cave, relocs)
    assert data[off(text_cave):off(text_cave) + text_len] == b'\xff' * text_len
    data[off(text_cave):off(text_cave) + text_len] = sections['text']

    # OM1_CROP_MIN=1 (diagnostic): NOP the `call cr_el` inside cr_gx so cr_on stays 0
    # and every cr_on-gated hook (AF-spec remap, save guard, histogram trim, zoom remap,
    # aspect-set intercept, SI re-apply, grids) runs as a pure pass-through.  Only the
    # menu / icons / strings / frame lines stay active.
    if os.environ.get('OM1_CROP_MIN', '') == '1':
        gx_off = sy['cr_gx_hook'] - text_cave
        el_off = sy['cr_el'] - text_cave
        patched = False
        for i in range(gx_off, gx_off + 0x60):
            if data[off(text_cave) + i] == 0xCD:
                raw = int.from_bytes(data[off(text_cave) + i + 1:off(text_cave) + i + 4], 'little')
                rel = raw & 0xFFFF
                if rel & 0x8000:
                    rel -= 0x10000
                tgt = (text_cave + i) + rel
                if tgt == sy['cr_el']:
                    data[off(text_cave) + i:off(text_cave) + i + 5] = b'\xcb' * 5
                    patched = True
                    print(f'[crop] OM1_CROP_MIN: cr_el call NOPed at 0x{text_cave + i:08x} — all cr_on-gated hooks pass through')
                    break
        assert patched, 'OM1_CROP_MIN: cr_el call not found in cr_gx'

    # 3. Allocate gui_data cave in Section 1 (preferred) or Section 2 (fallback for tight Sec 1 derivatives)
    gui_cave = find_free_cave(
        data, len(gui_blob),
        [(cfg['sec1_min'], cfg['sec1_max']), (cfg['sec2_min'], cfg['sec2_max'])],
        align=16,
    )
    assert data[off(gui_cave):off(gui_cave) + len(gui_blob)] == b'\xff' * len(gui_blob)
    data[off(gui_cave):off(gui_cave) + len(gui_blob)] = gui_blob
    gaddr = lambda name: gui_cave + gui_offs[name]

    print(
        f'[crop] .text cave 0x{text_cave:08x} ({text_len} B, Sec1); '
        f'gui_data cave 0x{gui_cave:08x} ({len(gui_blob)} B, '
        f'{"Sec1" if gui_cave < cfg["sec1_max"] else "Sec2"})'
    )

    # Fill cr_szr_ptr, cr_str_next, and icon descriptors cr_d0..cr_d8 inside relocated .text
    put32(sy['cr_szr_ptr'], gaddr('cr_szr_tab'))
    put32(sy['cr_str_next'], str_chain_target)
    for k, ic in enumerate(icons):
        st_len = len(bytes.fromhex(ic['hex']))
        pay_addr = gaddr(f'cr_pay{k}')
        assert pay_addr % 8 == 0
        struct.pack_into(
            '<6H3I', data, off(sy[f'cr_d{k}']),
            14, ic['w'], ic['h'], 8, 0, 0, st_len, pay_addr + 0x40000000, 0,
        )

    # 4. Patch selection tables (VR, RR, SR, SCP pic list, 3 Menu lists, IA screen name rec, RT)
    put32(VR + 4, sy['cr_vlist'])
    put16(VR + 12, 8)

    RR = cfg['rr']
    assert (u32(RR + 8), u16(RR + 12), u16(RR + 14)) == (cfg['rmap'], 6, 0xFFFF)
    pairs = [struct.unpack_from('<HH', data, off(cfg['rmap']) + 4 * i) for i in range(6)]
    assert pairs == [(1, 1), (3, 3), (2, 2), (4, 4), (9, 9), (10, 1)], pairs
    pairs += [(5, 5), (6, 6), (7, 7)]
    data[off(sy['cr_rmap']):off(sy['cr_rmap']) + 36] = b''.join(struct.pack('<HH', *p) for p in pairs)
    put32(RR + 8, sy['cr_rmap'])
    put16(RR + 12, 9)

    put16(SR + 2, 8)
    put32(SR + 4, gaddr('cr_stra'))
    put32(SR + 8, gaddr('cr_strb'))

    put32(cfg['scp_ref_ptr'], gaddr('cr_lst'))
    put32(cfg['scp_ref_cnt'], 8)

    for k, (rec, _lst) in enumerate(cfg['menu_lists']):
        put16(rec + 2, 9)
        put32(rec + 4, gaddr(f'cr_ml{k}'))

    R = cfg['ia_rec']
    assert (u16(R), u16(R + 2), u32(R + 4), u32(R + 8)) == (0, 6, cfg['ia_title'], cfg['ia_list'])
    put16(R + 2, 9)
    put32(R + 8, gaddr('cr_ml0'))

    for a, rt_off in cfg['rt_ptrs']:
        assert u32(a) == RT + rt_off, hex(a)
        put32(a, gaddr('cr_rtab') + (16 if rt_off else 0))
    for a, old_b, new_b in cfg['rt_bytes']:
        assert data[off(a)] == old_b, hex(a)
        data[off(a)] = new_b

    # 5. Live-view / playback switches
    for jt, c6, c7, n6, n7 in cfg['sw6']:
        assert (u32(jt + 24), u32(jt + 28)) == (c6, c7), hex(jt)
        put32(jt + 24, sy[n6])
        put32(jt + 28, sy[n7])
    for (jt, c6, c7), n6, n7 in ((cfg['lr'], 'cr_lr6', 'cr_lr7'), (cfg['oa'], 'cr_oa6', 'cr_oa7')):
        assert (u32(jt + 24), u32(jt + 28)) == (c6, c7), hex(jt)
        put32(jt + 24, sy[n6])
        put32(jt + 28, sy[n7])
    wjt, wx, wa, wb = cfg['wide_jt']
    assert [u32(wjt + 4 * k) for k in range(11)] == [wx, wa, wb, wb, wa, wa, wa, wa, wa, wa, wb]
    put32(wjt + 24, wb)
    put32(wjt + 28, wb)

    # 6. Display areas, AF point grids, shooting-screen frame boxes, frame-line styles (FT)
    # OM1_CROP_LCD_GEO=base (diagnostic): give the REAR-screen display-area row 6/7 and the frame
    # boxes 6/7 their 16:9 base geometry instead of the crop's true area — the real LCD output
    # pipeline is the one display path that rejected the synthetic crop windows on hardware
    # (EVF is unaffected), so this isolates the LCD-only tables while everything else stays.
    lcd_geo = os.environ.get('OM1_CROP_LCD_GEO', '')
    for ti, (t, (sw, _sh)) in enumerate(cfg['disp_areas']):
        rows = [struct.unpack_from('<HH', data, off(t) + 4 * k) for k in range(11)]
        assert rows[0] == (0, 0) and rows[5:9] == [(0, 0)] * 4, hex(t)
        h4 = rows[1][1]
        if lcd_geo in ('base', 'full') and ti == 0:
            # rear screen only.  'base': 16:9 area;  'full': the whole panel — the
            # base-aspect AF frame never leaves the picture window, which is what the
            # rear OSD pipeline requires (it hard-faults on frame positions outside
            # the configured picture area; the live view then shows the full panel
            # with the crop marked by frame lines).
            if lcd_geo == 'base':
                new = {5: rows[1], 6: rows[3], 7: rows[3]}
            else:
                full = max(rows[1:5], key=lambda r: r[0] * r[1])
                new = {5: full, 6: full, 7: full}
            print(f'[crop] LCD geo {lcd_geo} (rear screen): 5/6/7 -> {new[5]}, {new[6]}, {new[7]}')
        else:
            new = {
                5: (2 * round(h4 * 5 / 4 / 2), h4),
                6: (sw, 2 * round(sw * 24 / 65 / 2)),
                7: (sw, 2 * round(sw * 9 / 21 / 2)),
            }
        for i, (w, h) in new.items():
            struct.pack_into('<HH', data, off(t) + 4 * i, w, h)

    for t, r43, r169 in cfg['af_grids']:
        rows = [struct.unpack_from('<HH', data, off(t) + 4 * k) for k in range(11)]
        assert rows[0] == (0, 0) and rows[1] == r43 and rows[3] == r169 and rows[5:9] == [(0, 0)] * 4
        for i, v in ((5, r43), (6, r169), (7, r169)):
            struct.pack_into('<HH', data, off(t) + 4 * i, *v)

    for t, w, r6, r7 in cfg['frame_boxes']:
        assert struct.unpack_from('<4H', data, off(t)) == (0, 0, 0, 0)
        if lcd_geo in ('base', 'full'):
            base_box = struct.unpack_from('<4H', data, off(t + 8 * 3))
            for i in (6, 7):
                struct.pack_into('<4H', data, off(t + 8 * i), *base_box)
            print(f'[crop] LCD geo {lcd_geo} (diagnostic): frame boxes 6/7 @ 0x{t:08x} -> {base_box}')
            continue
        for i, stock, (rw, rh) in ((6, r6, (65, 24)), (7, r7, (21, 9))):
            assert struct.unpack_from('<4H', data, off(t + 8 * i)) == stock, hex(t)
            h = 2 * round(w * rh / rw / 2)
            struct.pack_into('<4H', data, off(t + 8 * i), 0, w, (240 - h) // 2, (240 - h) // 2 + h)

    FT = cfg['ft']
    assert [u32(FT + 20 * k) for k in range(24)] == list(range(8, 32))
    for sid, r in CR_FRAMES.items():
        e = FT + 20 * (sid - 8)
        assert bytes(data[off(e):off(e) + 20]) == struct.pack('<IIH4hH', sid, 0, 1, 0, 0, 0, 0, 0), sid
        data[off(e):off(e) + 20] = struct.pack('<IIH4hH', sid, 1, 1, *r, 0)

    # OM-1 / OM-1 II native 1600x1200 EVF Style 1/2 frame table (styles 2..7 + 33/34/35)
    # and container visibility switch (show EVF Style 1/2 container for 2..7 and 33..35).
    put32(evf12_ptr_site, gaddr('cr_evf12_ft'))
    data[off(evf12_cnt_site)] = 6 + len(evf12_extra)
    patch_exact(
        evf12_vis_site,
        bytes.fromhex('a002c81ba003c817a004c813a005c80fa006c80ba007c807ca11'),
        bytes.fromhex('a002c427a008c417a021c41fa024c40fca19cbcbcbcbcbcbcbcb'),
        'evf12_vis',
    )

    # 6b. Sweep for EVERY remaining aspect-indexed area table with zero hidden rows.
    # The stock firmware leaves the hidden aspects' rows (5..8) zeroed in every copy of
    # these tables, and the display-setup / AF-target code reads them by the RAW aspect
    # id — so XPan / 21:9 hand the real display pipeline a (0, 0) area and it crashes
    # on hardware (the emulator tolerates it). Fill rows 5 / 6 / 7 of each with its
    # base-aspect geometry (16:9 / 4:3), the same rule used everywhere else.
    filled = []
    z16 = bytes(16)
    spos = 0
    seen_t = set()
    while True:
        zi = data.find(z16, spos)
        if zi == -1:
            break
        spos = zi + 1
        t = zi - 20
        if t < 0 or t % 2:
            continue
        a = BASE + t
        if a in seen_t:
            continue
        rows = [struct.unpack_from('<HH', data, t + 4 * k) for k in range(11)]
        if rows[0] != (0, 0) or any(r != (0, 0) for r in rows[5:9]):
            continue
        if not all(w and 64 <= w <= 4000 and h and 32 <= h <= 3000 for w, h in rows[1:5]):
            continue
        if not all(r == (0, 0) or (64 <= r[0] <= 4000 and 32 <= r[1] <= 3000) for r in rows[9:11]):
            continue
        seen_t.add(a)
        h4, sw = rows[1][1], rows[3][0]
        if rows[3][1] == rows[1][1] or rows[3][0] == rows[1][0]:
            new = {5: rows[1], 6: rows[3], 7: rows[3]}        # point / rect style
            kind = 'rect'
        else:
            new = {5: (2 * round(h4 * 5 / 4 / 2), h4), 6: (sw, 2 * round(sw * 24 / 65 / 2)), 7: (sw, 2 * round(sw * 9 / 21 / 2))}
            kind = 'area'
        for i, (w, h) in new.items():
            struct.pack_into('<HH', data, t + 4 * i, w, h)
        filled.append(f'0x{a:08x}({kind})')
    if filled:
        print(f'[crop] aspect tables filled with base geometry: {", ".join(filled)}')

    # 6c. Sweep for picture-area tables whose hidden rows carry the STOCK 5:4/7:6/6:5
    # geometry (non-zero).  EXPERIMENTATION ONLY (OM1_CROP_FILL_HIDDEN=1): on real
    # hardware the verified-stable configuration predates this sweep, and filling
    # these tables did not fix the rear-screen crash — consumers that read them may
    # run deeper with valid-looking data than with the stock zeros.  Off by default.
    filled2 = []
    if os.environ.get('OM1_CROP_FILL_HIDDEN', '') == '1':

        def _dims_ok(w, h):
            return w and 64 <= w <= 4000 and h and 32 <= h <= 3000

        n = len(data)
        for t in range(0, n - 44, 2):
            r1 = struct.unpack_from('<HH', data, t + 4)
            if not (_dims_ok(*r1) and abs(r1[1] - r1[0] * 3 / 4) < 4):
                continue
            r3 = struct.unpack_from('<HH', data, t + 12)
            if not (_dims_ok(*r3) and abs(r3[1] - r3[0] * 9 / 16) < 4):
                continue
            r2 = struct.unpack_from('<HH', data, t + 8)
            if not (_dims_ok(*r2) and abs(r2[1] - r2[0] * 2 / 3) < 5):
                continue
            r4 = struct.unpack_from('<HH', data, t + 16)
            if not (_dims_ok(*r4) and abs(r4[1] - r4[0]) < 4):
                continue
            r9 = struct.unpack_from('<HH', data, t + 36)
            if not (_dims_ok(*r9) and abs(r9[1] - r9[0] * 4 / 3) < 5):
                continue
            if any(struct.unpack_from('<HH', data, t + 4 * k) == (0, 0) for k in (0, 5, 6, 7)):
                continue
            a = BASE + t
            h4, sw = r1[1], r3[0]
            new = {
                5: (2 * round(h4 * 5 / 4 / 2), h4),
                6: (sw, 2 * round(sw * 24 / 65 / 2)),
                7: (sw, 2 * round(sw * 9 / 21 / 2)),
            }
            cur = {k: struct.unpack_from('<HH', data, t + 4 * k) for k in (5, 6, 7)}
            if all(new[k] == cur[k] for k in (5, 6, 7)):
                continue
            for i, (w, h) in new.items():
                struct.pack_into('<HH', data, t + 4 * i, w, h)
            filled2.append(f'0x{a:08x}')

    if filled2:
        print(f'[crop] hidden-geometry aspect tables filled: {", ".join(filled2)}')

    # 7. Redirect GV_SITES, 4 grid builders (bg_sites), and facade SetValue (sx_call)
    for a in cfg['gv_sites']:
        assert bytes(data[off(a):off(a) + 3]) == b'\x2c\x0d\x01', hex(a)
        c = next(c for c in range(a + 3, a + 12) if data[off(c)] == 0xDD)
        assert (c + struct.unpack_from('<i', data, off(c) + 1)[0]) & 0xFFFFFFFF == cfg['gv_fn'], hex(a)
        assert bytes(data[off(c) + 5:off(c) + 7]) == b'\xf0\x1c', hex(a)
        to = 'cr_gvl' if a in cfg['label_sites'] else 'cr_gvf' if a == cfg['frame_site'] else 'cr_gv'
        struct.pack_into('<i', data, off(c) + 1, sy[to] - c)

    for c in cfg['bg_sites']:
        assert data[off(c)] == 0xDD, hex(c)
        assert (c + struct.unpack_from('<i', data, off(c) + 1)[0]) & 0xFFFFFFFF == cfg['gv_fn'], hex(c)
        assert bytes(data[off(c) + 5:off(c) + 7]) == b'\xf0\x1c', hex(c)
        struct.pack_into('<i', data, off(c) + 1, sy['cr_bgv'] - c)

    struct.pack_into('<i', data, off(sx_addr) + 1, sy['cr_sxset'] - sx_addr)

    for a in cfg.get('gc269_sites', ()):
        o = off(a)
        b = bytes(data[o:o + 15])
        if b[:6] == b'\xf0\x08\x3d\xf8\x2a\x0c' and b[6] == 0x21 and b[8:13] == b'\x2c\x0d\x01\xf0\xf2':
            a1_insn = b[2:3] + b[6:8]           # mov sp,a1; add XX,a1 (3 B)
            call_va = a + 3
        elif b[:8] == b'\xf0\x08\x2c\x0d\x01\xf8\x2a\x0c' and b[8] == 0x25 and b[11:15] == b'\xf1\x6d\xf0\xf2':
            a1_insn = b[8:13]                   # mov YYYY,a1; add d3,a1 (5 B)
            call_va = a + 5
        else:
            raise AssertionError(f'Unexpected gc269_site bytes at 0x{a:08x}: {b.hex()}')
        patch = a1_insn + b'\xdd' + struct.pack('<i', sy['cr_gc269'] - call_va) + b'\x00\x0c\xcb\xcb\xcb'
        data[o:o + len(patch)] = patch

    # 8. Install all 15 assembled & relocated hook stubs
    skip_hooks = set()
    _en = os.environ.get('OM1_CROP_EN_SI_SPEC', '')
    if _en in ('', 'spec'):
        # DEFAULT: the AF-spec remap hook (cr_spec) is installed and gated on the eye-sensor
        # state (CR_EYE == 2).  cr_spec runs when a joystick input builds the stock AF target
        # screen; with the eye at the finder the crop's ratio is remapped to its base (5 -> 1,
        # 6/7 -> 3) so the base-aspect AF target layout is found and the AF frame is drawn and
        # moved on the EVF.  On real OM-1 hardware the rear OSD deadlocks drawing that layout
        # over the crop picture (freeze, then watchdog reset — six diagnostic builds; om-emu
        # runs the same code without faulting), so with the eye away the spec keeps the raw
        # hidden-aspect id and no AF target overlay is drawn on the rear screen.  The gate
        # must be the live eye state: the screen/aspect objects only carry the boot-time
        # device and never change on a runtime LCD <-> EVF switch (a +608 gate passed only
        # when om-emu booted with --device evf, and failed on every real camera).
        # The SI re-apply hook (cr_si/cr_chk, a start-up safety net) stays stock: it is a
        # pass-through once the start-up is over and was never needed.
        # See docs/CROP_MODES_PITFALLS.md §0.2.
        skip_hooks = {'hook_si'}
        print('[crop] AF-spec remap + cr_gc269 installed (AF target frame on both Rear LCD and EVF)')
    elif _en == 'off':
        skip_hooks = {'hook_si', 'hook_crg'}
        print('[crop] OM1_CROP_EN_SI_SPEC=off: AF-spec remap + SI re-apply hooks left stock')
    elif _en == 'si':
        skip_hooks = {'hook_crg'}
        print('[crop] OM1_CROP_EN_SI_SPEC=si: SI re-apply hook only (AF-spec remap stock)')
    elif _en == 'all':
        print('[crop] OM1_CROP_EN_SI_SPEC=all: all hooks enabled (eye-gated AF-spec remap + SI re-apply)')
    else:
        raise SystemExit(f'OM1_CROP_EN_SI_SPEC={_en!r}: use off | si | spec | all')
    for hname, (haddr, hexpect) in cfg['hooks'].items():
        if hname in skip_hooks:
            continue
        if hname == 'hook_str' and str_chain_target:
            data[off(haddr):off(haddr) + len(hexpect)] = bytes(sections[hname])
        else:
            patch_exact(haddr, hexpect, bytes(sections[hname]), hname)

    # OM1_CROP_NO_TPAREA=1 (diagnostic): never re-register the touch-panel drag
    # area when the AF target moves (e14p). The registration runs only on real
    # hardware (Set_Touch_Panel_Ctrl_Area, gated on setting 4513 in {4, 8}) and
    # is the rear-screen-only chain left after the LCD geometry diagnostic.
    if os.environ.get('OM1_CROP_NO_TPAREA', '') == '1':
        if target == 'e14p':
            patch_exact(0x60ba4c29, bytes.fromhex('c90b'), bytes.fromhex('ca0b'), 'no_tparea')
            print('[crop] OM1_CROP_NO_TPAREA: touch-area re-registration disabled (diagnostic)')
        else:
            print('[crop] OM1_CROP_NO_TPAREA: not implemented for e143, skipped')
    # OM1_CROP_NO_TOUCHCHAIN=1 (diagnostic, supersedes NO_TPAREA): make the whole
    # touch-area update handler (runs on every AF-target settings write on real
    # hardware, rear screen only, never in om-emu) return immediately.
    if os.environ.get('OM1_CROP_NO_TOUCHCHAIN', '') == '1':
        if target == 'e14p':
            patch_exact(
                0x60ba4bef,
                bytes.fromhex('96832ca111dd186a86'),
                bytes.fromhex('fcce010000f0dfe01c'),   # mov 0xF0000001,d2 ; ret [d2,d3,a2],28
                'no_touchchain',
            )
            print('[crop] OM1_CROP_NO_TOUCHCHAIN: touch-area update handler disabled (diagnostic)')
        else:
            print('[crop] OM1_CROP_NO_TOUCHCHAIN: not implemented for e143, skipped')

    # 9. Raise Section 1 (and Section 2 if used) end words to cover new caves
    for c_addr, c_len in ((text_cave, text_len), (gui_cave, len(gui_blob))):
        c_end = c_addr + c_len
        if cfg['sec1_min'] <= c_addr < cfg['sec1_max']:
            cur_end1 = u32(cfg['end1'])
            new_end1 = max(cur_end1, (c_end + 0xFF) & ~0xFF)
            assert new_end1 <= cfg['sec1_max'], f'Section 1 overflow: 0x{new_end1:08x}'
            if new_end1 != cur_end1:
                put32(cfg['end1'], new_end1)
                print(f'[crop] section end word 1: 0x{cur_end1:08x} -> 0x{new_end1:08x}')
        elif cfg['sec2_min'] <= c_addr < cfg['sec2_max']:
            cur_end2 = u32(cfg['end2'])
            new_end2 = max(cur_end2, (c_end + 0xFF) & ~0xFF)
            assert new_end2 <= cfg['sec2_max'], f'Section 2 overflow: 0x{new_end2:08x}'
            if new_end2 != cur_end2:
                put32(cfg['end2'], new_end2)
                print(f'[crop] section end word 2: 0x{cur_end2:08x} -> 0x{new_end2:08x}')

    print(
        f'[crop] applied 5:4 / XPan (65:24) / 21:9 + frame lines + strip grids + '
        f'AF/Zoom/Histogram/Playback + save-guard/restore ({target})'
    )
    return bytes(data)


def main(src_path=None, dst_path=None, target='e14p'):
    if src_path is None:
        ap = argparse.ArgumentParser(description='Apply OM-1 Crop Modes patch to a descrambled main block.')
        ap.add_argument('--target', choices=('e14p', 'e143'), required=True)
        ap.add_argument('--base', required=True)
        ap.add_argument('--out', required=True)
        a = ap.parse_args()
        src_path, dst_path, target = a.base, a.out, a.target
    with open(src_path, 'rb') as f:
        raw = f.read()
    patched = apply_crop_modes(raw, target)
    with open(dst_path, 'wb') as f:
        f.write(patched)
    return dst_path


if __name__ == '__main__':
    main()
