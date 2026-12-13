#!/usr/bin/env python3
"""Crop modes (5:4, XPan 65:24, 21:9) with live-view frame lines for OM-1 (E14P and E143).

Ported from caduceus-om3 (firmware/crop.py + firmware/src/crop.s) and adapted for
both OM-1 II ported base (E14P) and Stock OM-1 v1.9 (E143) + compatible derivatives.
Pure Python stdlib only (no external compiler required).
"""
import json
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from mn10300_asm import Assembler

BASE = 0x60021020
RATIO = {6: 24 / 65, 7: 9 / 21}
CODE = {6: (24 << 8) | 65, 7: (9 << 8) | 21}

CR_IC0 = 0x7FC4
CR_NIC = 9
CR_ST0 = 0x7F68

# Frame line styles 8..31 (24 x 20B {u32 style, u32 on, u16 kind, i16 x0, y0, x1, y1, u16 0}):
# Rear 900x600: XPan 26, 21:9 27, 5:4 29. EVF 800x600: XPan 30, 21:9 31, 5:4 22.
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
        'end1': 0x60045f05, 'sec1_min': 0x6030d000, 'sec1_max': 0x6034d000,
        'end2': 0x60045f0d, 'sec2_min': 0x606f7000, 'sec2_max': 0x60710000,
        'vr': 0x606008a0, 'vlist': 0x605fbac6,
        'rr': 0x605c22fc, 'rmap': 0x605c2254,
        'sr': 0x61528dc0, 'sr_a': 0x61527464, 'sr_b': 0x615274a0,
        'scp_list': 0x61516428, 'scp_ref_ptr': 0x61517938, 'scp_ref_cnt': 0x6151793c,
        'scp_pics': (472, 471, 473, 475, 2421),
        'menu_lists': (
            (0x614f0400, 0x614eda24, 'cr_ml0'),
            (0x6154c15c, 0x61549b78, 'cr_ml1'),
            (0x6155b1d8, 0x6155aaf8, 'cr_ml2'),
        ),
        'menu_strs': (292, 291, 293, 1786, 295, 3261),
        'ia_rec': 0x6153e8e0, 'ia_title': 0x6153e878, 'ia_list': 0x6153e880,
        'ia_sz_rec': 0x6153e8f0,
        'rt': 0x615c315c,
        'rt_ptrs': ((0x6128b193, 10), (0x6128b1a6, 0), (0x6128b1db, 10)),
        'rt_bytes': ((0x6128b1ba, 12, 18), (0x6128b1c9, 5, 8), (0x6128b1cf, 22, 34), (0x6128b1d6, 22, 34), (0x6128b1ee, 12, 18)),
        'w0': 0x606c5340, 'h0': 0x606c54f0,
        'rec_table': 0x60f08690, 'nrec': 20,
        'whc_main': 0x60647cf8, 'idwh_main': 0x60e8a870,
        'wh4': (0x6037c248, 0x6037c270, 0x6037c298, 0x6037c2c0, 0x6037c354, 0x6037c37c, 0x6037c3a4, 0x6037c3cc, 0x6037c3f4, 0x6037c41c, 0x606a9f70),
        'whc6': (0x60647cfe, 0x606a9a5e, 0x606a9cf2, 0x606a9d34),
        'idwh8': (0x60361b8c, 0x60361be4, 0x60361c34, 0x60e8a550, 0x60e8a5a0, 0x60e8a5f0, 0x60e8a640, 0x60e8a6e0, 0x60e8a780, 0x60e8a870, 0x60e8a910, 0x60e8a960, 0x60e8a9b0),
        'split9': (0x606c56a0, 0x606c56c4),
        'raw_af_jt': (0x606c523c, 0x60548f13, 0x60548eba, 0x60548ee3),
        'wide_jt': (0x60e81fc0, 0x60bfd0a1, 0x60bfd086, 0x60bfd091),
        'sw6': (
            (0x60e828d8, 0x60c03be4, 0x60c03be9, 'cr_os6', 'cr_os7', 0x60c03c0a + 5),
            (0x60e82904, 0x60c03df4, 0x60c03df9, 'cr_fz6', 'cr_fz7', 0x60c03e1a + 5),
            (0x60e82930, 0x60c04017, 0x60c0401c, 'cr_ta6', 'cr_ta7', 0x60c0403d + 5),
            (0x60e84840, 0x60c0d45c, 0x60c0d461, 'cr_sa6', 'cr_sa7', 0x60c0d476 + 3),
            (0x60e8d7d4, 0x60c1a495, 0x60c1a49a, 'cr_sb6', 'cr_sb7', 0x60c1a4af + 3),
            (0x60e8dd94, 0x60c1c382, 0x60c1c387, 'cr_sc6', 'cr_sc7', 0x60c1c39c + 3),
            (0x60e9fa18, 0x60c5a346, 0x60c5a34b, 'cr_pb6', 'cr_pb7', 0x60c5a360 + 3),
        ),
        'lr': (0x60e752a0, 0x60be6de6, 0x60be6dee, 0x60be6e10),
        'oa': (0x60e828ac, 0x60c03a80, 0x60c03a88, 0x60c03aaa),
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
        'gv_fn': 0x610f1346,
        'gv_sites': (
            0x611c6f21, 0x6121da72, 0x61220c04, 0x61220d3f, 0x61223692, 0x61223aff, 0x61223d70, 0x61223ebc,
            0x61224073, 0x6122451b, 0x61224a4b, 0x61224cd9, 0x61224ed2, 0x6122645e, 0x61229dd8, 0x61229f70,
        ),
        'label_sites': (0x611c6f21, 0x61220c04, 0x61220d3f),
        'frame_site': 0x61223aff,
        'frame_ret_size': 48 + 28,
        'frame_this_off': -2834,
        'frame_evf_off': 6356,
        'hook_ic': 0x610e9069,
        'hook_str': 0x610e90fe,
        'hook_cz1': (0x60c0439e, 0x60c043a3),
        'hook_cz2': (0x60c02eac, 0x60c02eb1),
        'hook_cz3': (0x611e7aab, 0x611e7ab1),
        'hook_crg': (0x611bb3eb, 0x611bb3f1),
        'za_gar': 0x60c0357c,  # call target from cdbbf1 at 0x60c0439e -> 0x60c0439e - 0xe22? Wait: computed dynamically!
    },
    'e143': {
        'end1': 0x60045e3a, 'sec1_min': 0x602f5000, 'sec1_max': 0x6034d000,
        'end2': 0x60045e42, 'sec2_min': 0x60714eb4, 'sec2_max': 0x60750800,
        'vr': 0x60618288, 'vlist': 0x60613544,
        'rr': 0x605dbb00, 'rmap': 0x605dba58,
        'sr': 0x61509580, 'sr_a': 0x61507bd0, 'sr_b': 0x61507c0c,
        'scp_list': 0x614f7378, 'scp_ref_ptr': 0x614f8810, 'scp_ref_cnt': 0x614f8814,
        'scp_pics': (472, 471, 473, 475, 2421),
        'menu_lists': (
            (0x614d0a94, 0x614ce100, 'cr_ml0'),
            (0x6152b97c, 0x61529380, 'cr_ml1'),
            (0x6153a3ec, 0x61539d30, 'cr_ml2'),
        ),
        'menu_strs': (292, 291, 293, 1786, 295, 3261),
        'ia_rec': 0x6151ee30, 'ia_title': 0x6151edc8, 'ia_list': 0x6151edd0,
        'ia_sz_rec': 0x6151ee40,
        'rt': 0x615a145c,
        'rt_ptrs': ((0x61278a30, 10), (0x61278a43, 0), (0x61278a78, 10)),
        'rt_bytes': ((0x61278a57, 12, 18), (0x61278a66, 5, 8), (0x61278a6c, 22, 34), (0x61278a73, 22, 34), (0x61278a8b, 12, 18)),
        'w0': 0x606e0464, 'h0': 0x606e0614,
        'rec_table': 0x60ef4754, 'nrec': 20,
        'whc_main': 0x60661350, 'idwh_main': 0x60e77410,
        'wh4': (0x6037945c, 0x60379484, 0x603794ac, 0x603794d4, 0x6037955c, 0x60379584, 0x603795ac, 0x603795d4, 0x603795fc, 0x60379624, 0x606c32f0),
        'whc6': (0x60661356, 0x606c2e0e, 0x606c30a2, 0x606c30e4),
        'idwh8': (0x60362dbc, 0x60362e14, 0x60362e64, 0x60e770f0, 0x60e77140, 0x60e77190, 0x60e771e0, 0x60e77280, 0x60e77320, 0x60e77410, 0x60e774b0, 0x60e77500, 0x60e77550),
        'split9': (0x606e07c4, 0x606e07e8, 0x606e08cc),
        'raw_af_jt': (0x606e0360, 0x6056ae1b, 0x6056adc2, 0x6056adeb),
        'wide_jt': (0x60e6e6c4, 0x60bedb83, 0x60bedb68, 0x60bedb73),
        'sw6': (
            (0x60e6efdc, 0x60bf4600, 0x60bf4605, 'cr_os6', 'cr_os7', 0x60bf4626 + 5),
            (0x60e6f008, 0x60bf4810, 0x60bf4815, 'cr_fz6', 'cr_fz7', 0x60bf4836 + 5),
            (0x60e6f034, 0x60bf4a33, 0x60bf4a38, 'cr_ta6', 'cr_ta7', 0x60bf4a59 + 5),
            (0x60e713e0, 0x60bfdd32, 0x60bfdd37, 'cr_sa6', 'cr_sa7', 0x60bfdd4c + 3),
            (0x60e7a92c, 0x60c0cab2, 0x60c0cab7, 'cr_sb6', 'cr_sb7', 0x60c0cacc + 3),
            (0x60e7aeec, 0x60c0e99f, 0x60c0e9a4, 'cr_sc6', 'cr_sc7', 0x60c0e9b9 + 3),
            (0x60e8cc4c, 0x60c4cb11, 0x60c4cb16, 'cr_pb6', 'cr_pb7', 0x60c4cb2b + 3),
        ),
        'lr': (0x60e61a98, 0x60bd7a9d, 0x60bd7aa5, 0x60bd7ac7),
        'oa': (0x60e6efb0, 0x60bf44a3, 0x60bf44ab, 0x60bf44cd),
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
        'gv_fn': 0x610e42e1,
        'gv_sites': (
            0x611b7db5, 0x6121045e, 0x61210593, 0x61212ba0, 0x61213006, 0x61213277, 0x612133c3, 0x61213573,
            0x61213a12, 0x61213f1b, 0x61214198, 0x61214384, 0x612158df, 0x612190c3, 0x6121925b,
        ),
        'label_sites': (0x611b7db5, 0x6121045e, 0x61210593),
        'frame_site': 0x61213006,
        'frame_ret_size': 48 + 28,
        'frame_this_off': -2802,
        'frame_evf_off': 6320,
        'hook_ic': 0x610dc004,
        'hook_str': 0x610dc099,
        'hook_cz1': (0x60bf4dab, 0x60bf4db0),
        'hook_cz2': (0x60bf38d4, 0x60bf38d9),
        'hook_cz3': (0x611d9009, 0x611d900f),
        'hook_crg': (0x611ac7c5, 0x611ac7cb),
    },
}


def h16(w, ratio):
    return int(round(w * ratio / 16)) * 16


def off(a):
    return a - BASE


def find_free_cave(data, size, sec1_range, sec2_range, align=16):
    """Find a contiguous 0xFF cave in Section 1 or Section 2."""
    for lo, hi in (sec1_range, sec2_range):
        s0 = (lo - BASE + align - 1) & ~(align - 1)
        e0 = hi - BASE
        run = 0
        start = s0
        # Scan backwards from hi? No, scan forward from s0 (just past end1/end2)
        for pos in range(s0, e0):
            if data[pos] == 0xFF:
                if run == 0:
                    # align start
                    a_pos = (pos + align - 1) & ~(align - 1)
                    if a_pos != pos:
                        continue
                    start = pos
                run = pos - start + 1
                if run >= size:
                    return BASE + start
            else:
                run = 0
    raise SystemExit(f'No free 0xFF cave of {size} bytes in Section 1/2')


def build_size_records(data, cfg):
    """Generate 3 x 266B Image Aspect screen records (5:4, XPan, 21:9) from W0/H0."""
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
    out = bytearray()
    for i in (5, 6, 7):
        wi, hi = row(W0, i), row(H0, i)
        out += struct.pack('<H', i)
        for k in range(11):
            s = txt(recs[0], k) if k in RAW else f'{wi[cls[k]]}x{hi[cls[k]]}'
            b = s.encode('utf-16-le')
            assert len(b) <= 22, s
            out += b + bytes(24 - len(b))
    assert len(out) == 3 * 266
    return bytes(out)


def assemble_cave(base_addr, data, cfg, icons, sz_recs):
    """Assemble all crop-mode code & data at base_addr."""
    a = Assembler(base_addr)

    # External symbols
    a.define('cr_gv0', cfg['gv_fn'])
    a.define('cr_os_j', cfg['sw6'][0][5])
    a.define('cr_fz_j', cfg['sw6'][1][5])
    a.define('cr_ta_j', cfg['sw6'][2][5])
    a.define('cr_sa_j', cfg['sw6'][3][5])
    a.define('cr_sb_j', cfg['sw6'][4][5])
    a.define('cr_sc_j', cfg['sw6'][5][5])
    a.define('cr_pb_j', cfg['sw6'][6][5])
    a.define('cr_lr_j', cfg['lr'][3])
    a.define('cr_oa_j', cfg['oa'][3])
    a.define('ic_get_cont', cfg['hook_ic'] + 6)
    a.define('str_get_cont', cfg['hook_str'] + 1)
    a.define('cr_szb', cfg['hook_cz3'][1])
    a.define('cr_szt', cfg['ia_sz_rec'])
    a.define('cr_za1_back', cfg['hook_cz1'][1])
    a.define('cr_za2_back', cfg['hook_cz2'][1])
    a.define('cr_crg_back', cfg['hook_crg'][1])

    # Extract zoom getAspectRatio target from hook_cz1 (`cd rel16`)
    cz1_a = cfg['hook_cz1'][0]
    assert data[off(cz1_a)] == 0xcd
    za_gar = cz1_a + struct.unpack_from('<h', data, off(cz1_a) + 1)[0]
    a.define('cr_gar', za_gar)

    # Data tables
    a.label('cr_vlist')
    a.db(1, 3, 2, 4, 9, 5, 6, 7)

    a.align(4)
    a.label('cr_rmap')
    a.space(9 * 4)

    a.label('cr_stra')
    a.space(8 * 12)
    a.label('cr_strb')
    a.space(8 * 12)
    a.label('cr_lst')
    a.space(8 * 12)
    a.label('cr_ml0')
    a.space(9 * 12)
    a.label('cr_ml1')
    a.space(9 * 12)
    a.label('cr_ml2')
    a.space(9 * 12)
    a.label('cr_rtab')
    a.space(16 + 11 * 34)

    a.label('cr_szr_tab')
    a.ops.append(('raw', sz_recs))

    # Variables
    a.align(4)
    a.label('cr_fra')
    a.dw(0)
    a.label('cr_fsp')
    a.dw(0)
    a.label('cr_fsv')
    a.space(16)
    a.label('cr_fval')
    a.db(0)
    a.label('cr_lval')
    a.db(0)
    a.align(2)

    # 7 live-view / playback 640-class box switches
    for lbl, reg_store, off_sp in (
        ('cr_os', 'sp', 40),
        ('cr_fz', 'sp', 40),
        ('cr_ta', 'sp', 36),
    ):
        for idx, h in ((6, 240), (7, 272)):
            a.label(f'{lbl}{idx}')
            a.emit('mov', 640, 'd0')
            a.emit('mov', 'd0', (off_sp, 'sp'))
            a.emit('mov', h, 'd0')
            a.emit('jmp', f'{lbl}_j')

    for lbl, rw, rh in (('cr_sa', 'd3', 'd2'), ('cr_sb', 'd1', 'd0'), ('cr_sc', 'd0', 'd1'), ('cr_pb', 'a0', 'd2')):
        for idx, h in ((6, 240), (7, 272)):
            a.label(f'{lbl}{idx}')
            a.emit('mov', 640, rw)
            a.emit('mov', h, rh)
            a.emit('jmp', f'{lbl}_j')

    # Live view crop ratio (lr) and getOutputAspect (oa)
    for lbl, off_sp in (('cr_lr', 24), ('cr_oa', 12)):
        for idx, rw, rh in ((6, 65, 24), (7, 21, 9)):
            a.label(f'{lbl}{idx}')
            a.emit('mov', rw, 'd0')
            a.emit('mov', 'd0', (off_sp, 'sp'))
            a.emit('mov', rh, 'd0')
            a.emit('jmp', f'{lbl}_j')

    # cr_gv: 5 -> 1, 6/7 -> 3
    a.label('cr_gv')
    a.emit('mov', 'a0', (8, 'sp'))
    a.emit('call', 'cr_gv0', ['d2', 'd3', 'a2', 'a3'], 28)
    a.emit('mov', (8, 'sp'), 'a0')
    a.emit('mov', ('a0',), 'd1')
    a.emit('cmp', 5, 'd1')
    a.emit('bne', '1f')
    a.emit('mov', 1, 'd1')
    a.emit('mov', 'd1', ('a0',))
    a.emit('bra', '9f')
    a.label(1)
    a.emit('cmp', 6, 'd1')
    a.emit('beq', '2f')
    a.emit('cmp', 7, 'd1')
    a.emit('bne', '9f')
    a.label(2)
    a.emit('mov', 3, 'd1')
    a.emit('mov', 'd1', ('a0',))
    a.label(9)
    a.emit('ret', ['d2', 'd3', 'a2', 'a3'], 28)

    # cr_gvl: 5 -> 4 (1:1), 6 -> 3 (16:9), 7 -> 2 (3:2); saves real value in cr_lval
    a.label('cr_gvl')
    a.emit('mov', 'a0', (8, 'sp'))
    a.emit('call', 'cr_gv0', ['d2', 'd3', 'a2', 'a3'], 28)
    a.emit('mov', (8, 'sp'), 'a0')
    a.emit('mov', ('a0',), 'd1')
    a.emit('cmp', 5, 'd1')
    a.emit('bcs', '9f')
    a.emit('cmp', 8, 'd1')
    a.emit('bcc', '9f')
    a.emit('movbu', 'd1', ('cr_lval',))
    a.emit('cmp', 5, 'd1')
    a.emit('bne', '1f')
    a.emit('mov', 4, 'd1')
    a.emit('bra', '8f')
    a.label(1)
    a.emit('cmp', 6, 'd1')
    a.emit('bne', '2f')
    a.emit('mov', 3, 'd1')
    a.emit('bra', '8f')
    a.label(2)
    a.emit('mov', 2, 'd1')
    a.label(8)
    a.emit('mov', 'd1', ('a0',))
    a.label(9)
    a.emit('ret', ['d2', 'd3', 'a2', 'a3'], 28)

    # cr_gvf: maps 5->1, 6/7->3 and hooks frame_fn return -> cr_fst
    a.label('cr_gvf')
    a.emit('mov', 'a0', (8, 'sp'))
    a.emit('call', 'cr_gv0', ['d2', 'd3', 'a2', 'a3'], 28)
    a.emit('mov', 'd0', 'd2')
    a.emit('mov', (8, 'sp'), 'a0')
    a.emit('mov', ('a0',), 'd1')
    a.emit('cmp', 5, 'd1')
    a.emit('bcs', '9f')
    a.emit('cmp', 8, 'd1')
    a.emit('bcc', '9f')
    a.emit('movbu', 'd1', ('cr_fval',))
    a.emit('mov', 1, 'd3')
    a.emit('cmp', 5, 'd1')
    a.emit('beq', '1f')
    a.emit('mov', 3, 'd3')
    a.label(1)
    a.emit('mov', 'd3', ('a0',))
    a.emit('mov', ('cr_fra',), 'd1')
    a.emit('cmp', 0, 'd1')
    a.emit('bne', '9f')
    a.emit('mov', 'a3', ('cr_fsp',))
    a.emit('mov', (cfg['frame_ret_size'], 'sp'), 'd1')
    a.emit('mov', 'd1', ('cr_fra',))
    a.emit('mov', 'cr_fst', 'd1')
    a.emit('mov', 'd1', (cfg['frame_ret_size'], 'sp'))
    a.label(9)
    a.emit('mov', 'd2', 'd0')
    a.emit('ret', ['d2', 'd3', 'a2', 'a3'], 28)

    # cr_fst: swap frame style written into screen object -> 26, 27, 29, 30, 31, 22
    a.label('cr_fst')
    a.emit('mov', 'd0', ('cr_fsv',))
    a.emit('mov', 'd1', (('+', 'cr_fsv', 4),))
    a.emit('mov', 'a0', (('+', 'cr_fsv', 8),))
    a.emit('mov', 'a1', (('+', 'cr_fsv', 12),))
    a.emit('mov', ('cr_fsp',), 'a0')
    a.emit('movhu', ('a0',), 'd0')
    a.emit('movbu', ('cr_fval',), 'd1')
    a.emit('cmp', 5, 'd1')
    a.emit('beq', '5f')
    a.emit('cmp', 6, 'd1')
    a.emit('beq', '6f')
    a.emit('cmp', 7, 'd1')
    a.emit('bne', '8f')
    a.emit('cmp', 10, 'd0')
    a.emit('bne', '1f')
    a.emit('mov', 27, 'd0')
    a.emit('bra', '7f')
    a.label(1)
    a.emit('cmp', 16, 'd0')
    a.emit('bne', '8f')
    a.emit('mov', 31, 'd0')
    a.emit('bra', '7f')
    a.label(6)
    a.emit('cmp', 10, 'd0')
    a.emit('bne', '1f')
    a.emit('mov', 26, 'd0')
    a.emit('bra', '7f')
    a.label(1)
    a.emit('cmp', 16, 'd0')
    a.emit('bne', '8f')
    a.emit('mov', 30, 'd0')
    a.emit('bra', '7f')
    a.label(5)
    a.emit('cmp', 8, 'd0')
    a.emit('bne', '1f')
    a.emit('mov', 29, 'd0')
    a.emit('bra', '7f')
    a.label(1)
    a.emit('cmp', 32, 'd0')
    a.emit('bne', '8f')
    a.emit('mov', 'a0', 'a1')
    # add frame_this_off (2-byte or 6-byte) -> use mov + add or add imm? frame_this_off is ~ -2834, so use mov + add
    a.emit('mov', cfg['frame_this_off'], 'd1')
    a.emit('add', 'd1', 'a1')
    a.emit('mov', (cfg['frame_evf_off'], 'a1'), 'd1')
    a.emit('cmp', 5, 'd1')
    a.emit('bne', '8f')
    a.emit('mov', 22, 'd0')
    a.label(7)
    a.emit('movhu', 'd0', ('a0',))
    a.label(8)
    a.emit('mov', ('cr_fra',), 'd0')
    a.emit('mov', 'd0', 'mdr')
    a.emit('clr', 'd0')
    a.emit('mov', 'd0', ('cr_fra',))
    a.emit('mov', ('cr_fsv',), 'd0')
    a.emit('mov', (('+', 'cr_fsv', 4),), 'd1')
    a.emit('mov', (('+', 'cr_fsv', 8),), 'a0')
    a.emit('mov', (('+', 'cr_fsv', 12),), 'a1')
    a.emit('retf', [], 0)

    # cr_ic: serve CR_IC0..CR_IC0+8 + swap top bar 10934/10930/10932 when cr_lval is 5/6/7
    a.label('cr_ic')
    a.emit('mov', 'd0', 'd1')
    a.emit('exthu', 'd1')
    a.emit('cmp', 0, 'd1')
    a.emit('bne', '1f')
    a.emit('mov', 0, 'a0')
    a.emit('retf', [], 0)
    a.label(1)
    a.emit('cmp', CR_IC0, 'd1')
    a.emit('bcs', '2f')
    a.emit('cmp', CR_IC0 + CR_NIC, 'd1')
    a.emit('bcc', '2f')
    a.emit('add', -CR_IC0, 'd1')
    a.label(8)
    a.emit('asl2', 'd1')
    a.emit('mov', 'cr_ent', 'a0')
    a.emit('add', 'd1', 'a0')
    a.emit('retf', [], 0)
    a.label(2)
    a.emit('movbu', ('cr_lval',), 'd1')
    a.emit('cmp', 5, 'd1')
    a.emit('bcs', '9f')
    a.emit('cmp', 8, 'd1')
    a.emit('bcc', '9f')
    a.emit('mov', 'd1', 'a0')
    a.emit('mov', 'd0', 'd1')
    a.emit('exthu', 'd1')
    a.emit('cmp', 10934, 'd1')
    a.emit('beq', '5f')
    a.emit('cmp', 10930, 'd1')
    a.emit('beq', '6f')
    a.emit('cmp', 10932, 'd1')
    a.emit('beq', '7f')
    a.emit('bra', '9f')
    a.label(5)
    a.emit('mov', 'a0', 'd1')
    a.emit('cmp', 5, 'd1')
    a.emit('bne', '9f')
    a.emit('mov', 3, 'd1')
    a.emit('bra', '8b')
    a.label(6)
    a.emit('mov', 'a0', 'd1')
    a.emit('cmp', 6, 'd1')
    a.emit('bne', '9f')
    a.emit('mov', 4, 'd1')
    a.emit('bra', '8b')
    a.label(7)
    a.emit('mov', 'a0', 'd1')
    a.emit('cmp', 7, 'd1')
    a.emit('bne', '9f')
    a.emit('mov', 5, 'd1')
    a.emit('bra', '8b')
    a.label(9)
    a.emit('mov', 'd0', 'd1')
    a.emit('exthu', 'd1')
    a.emit('cmp', 0, 'd1')  # redundant but clean before jump to ic_get_cont
    a.emit('jmp', 'ic_get_cont')

    # cr_str: serve CR_ST0..CR_ST0+2 ("5:4", "XPan", "21:9")
    a.label('cr_str')
    a.emit('cmp', CR_ST0, 'd0')
    a.emit('bcs', '1f')
    a.emit('cmp', CR_ST0 + 3, 'd0')
    a.emit('bcc', '1f')
    a.emit('mov', 'd0', 'd1')
    a.emit('mov', -CR_ST0, 'd2')
    a.emit('add', 'd2', 'd1')
    a.emit('asl2', 'd1')
    a.emit('mov', 'cr_strs', 'a0')
    a.emit('add', 'd1', 'a0')
    a.emit('mov', ('a0',), 'a0')
    a.emit('ret', ['d2'], 8)
    a.label(1)
    a.emit('mov', 'd0', 'd2')
    a.emit('jmp', 'str_get_cont')

    # cr_szr: Image Aspect screen size records (hook_cz3)
    a.label('cr_szr')
    a.emit('cmp', 0, 'd2')
    a.emit('bne', '8f')
    a.emit('mov', (56, 'sp'), 'd0')
    a.emit('add', -5, 'd0')
    a.emit('cmp', 3, 'd0')
    a.emit('bcc', '8f')
    a.emit('mov', 266, 'd1')
    a.emit('mul', 'd0', 'd1')
    a.emit('mov', 'cr_szr_tab', 'a1')
    a.emit('add', 'd1', 'a1')
    a.emit('jmp', 'cr_szb')
    a.label(8)
    a.emit('mov', 'cr_szt', 'd0')
    a.emit('add', 'd0', 'a1')
    a.emit('jmp', 'cr_szb')

    # cr_za1 / cr_za2 / cr_zm: Zoom / Magnify
    a.label('cr_za1')
    a.emit('call', 'cr_gar', ['d2'], 16)
    a.emit('call', 'cr_zm', [], 0)
    a.emit('jmp', 'cr_za1_back')
    a.label('cr_za2')
    a.emit('call', 'cr_gar', ['d2'], 16)
    a.emit('call', 'cr_zm', [], 0)
    a.emit('jmp', 'cr_za2_back')
    a.label('cr_zm')
    a.emit('cmp', 5, 'd0')
    a.emit('bne', '1f')
    a.emit('mov', 1, 'd0')
    a.emit('bra', '9f')
    a.label(1)
    a.emit('cmp', 6, 'd0')
    a.emit('bcs', '9f')
    a.emit('cmp', 8, 'd0')
    a.emit('bcc', '9f')
    a.emit('mov', 3, 'd0')
    a.label(9)
    a.emit('ret', [], 0)

    # cr_spec: AF target screen spec ratio byte (5->1, 6/7->3)
    a.label('cr_spec')
    a.emit('movbu', ('a3',), 'd0')
    a.emit('cmp', 5, 'd0')
    a.emit('bne', '1f')
    a.emit('mov', 1, 'd0')
    a.emit('bra', '2f')
    a.label(1)
    a.emit('cmp', 6, 'd0')
    a.emit('bcs', '3f')
    a.emit('cmp', 8, 'd0')
    a.emit('bcc', '3f')
    a.emit('mov', 3, 'd0')
    a.label(2)
    a.emit('movbu', 'd0', ('a3',))
    a.label(3)
    # stock 6 bytes at hook_crg: mov (8,sp), a0 -> check actual stock bytes!
    # We'll replay the exact 6 bytes before jmp cr_crg_back:
    crg_b = data[off(cfg['hook_crg'][0]):off(cfg['hook_crg'][1])]
    a.ops.append(('raw', crg_b))
    a.emit('jmp', 'cr_crg_back')

    # Strings and icon descriptors
    a.align(4)
    a.label('cr_strs')
    a.dw('cr_s54', 'cr_sxp', 'cr_s219')
    a.label('cr_s54')
    a.dh(53, 58, 52, 0)
    a.label('cr_sxp')
    a.dh(88, 80, 97, 110, 0)
    a.label('cr_s219')
    a.dh(50, 49, 58, 57, 0)

    a.align(4)
    a.label('cr_ent')
    for k in range(9):
        a.dw(f'cr_d{k}')
    for k in range(9):
        a.label(f'cr_d{k}')
        a.dh(14, icons[k]['w'], icons[k]['h'], 8, 0, 0)
        st = bytes.fromhex(icons[k]['hex'])
        a.dw(len(st), ('+', f'cr_pay{k}', 0x40000000), 0)

    a.align(8)
    for k in range(9):
        a.label(f'cr_pay{k}')
        st = bytes.fromhex(icons[k]['hex'])
        a.ops.append(('raw', st))
        a.align(8)

    return a.assemble()


def apply_crop_modes(data_bytes, target):
    """Apply crop modes + frame lines to a descrambled main block bytearray/bytes."""
    cfg = CROP_TARGETS[target]
    data = bytearray(data_bytes)

    with open(os.path.join(HERE, 'crop_icons.json'), 'r', encoding='utf-8') as f:
        icons = json.load(f)

    def u16(a):
        return struct.unpack_from('<H', data, off(a))[0]

    def u32(a):
        return struct.unpack_from('<I', data, off(a))[0]

    def put16(a, v):
        struct.pack_into('<H', data, off(a), v)

    def put32(a, v):
        struct.pack_into('<I', data, off(a), v)

    # Check if already patched (VR pointing outside stock)
    if u32(cfg['vr'] + 4) != cfg['vlist']:
        raise SystemExit(f'ERROR: Crop modes already patched or conflicting VR at 0x{cfg["vr"]:08x}')

    # Build size records from stock W0/H0 BEFORE modifying W0/H0 (Wait: caduceus builds size_records AFTER modifying W0/H0!)
    # Modify Photo Size tables FIRST so build_size_records reads the new XPan/21:9 sizes!

    # 1. Photo sizes: W0 / H0 (24 size classes)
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

    # Recorded sizes
    NREC = cfg['nrec']
    assert u32(cfg['rec_table'] + 8 * NREC) == 0
    for k in range(NREC):
        lst = u32(cfg['rec_table'] + 8 * k)
        ents, a = [], lst
        while u32(a) != 128:
            ents.append(a)
            a += 12
        by = {u32(e): e for e in ents}
        if 6 not in by:
            continue
        wmax = max(u32(by[1] + 4), u32(by[3] + 4))
        for i in (6, 7):
            if u32(by[i] + 4):
                put32(by[i] + 4, wmax)
                put32(by[i] + 8, h16(wmax, RATIO[i]))

    # {w, h, code} and {id, 0, w, h}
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

    # All per-ratio tables
    for t, stride, wo in [(t, 4, 0) for t in cfg['wh4']] + [(t, 6, 0) for t in cfg['whc6']] + [(t, 8, 4) for t in cfg['idwh8']]:
        rows = [struct.unpack_from('<2H', data, off(t) + stride * k + wo) for k in range(9)]
        wmax = max(rows[0][0], rows[2][0])
        for i in (6, 7):
            a = t + stride * (i - 1) + wo
            put16(a, wmax)
            put16(a + 2, h16(wmax, RATIO[i]))
            if stride == 6:
                put16(a + 4, CODE[i])
    for t in cfg['split9']:
        W = list(struct.unpack_from('<9H', data, off(t)))
        H = list(struct.unpack_from('<9H', data, off(t) + 18))
        wmax = max(W[0], W[2])
        for i in (6, 7):
            W[i - 1] = wmax
            H[i - 1] = h16(wmax, RATIO[i])
        struct.pack_into('<9H', data, off(t), *W)
        struct.pack_into('<9H', data, off(t) + 18, *H)

    # RAW AspectFrame JT
    jt, c1, c2, c4 = cfg['raw_af_jt']
    assert [u32(jt + 4 * k) for k in range(9)] == [c1, c2, c2, c4, c4, c4, c4, c2, c4]
    put32(jt + 4 * 5, c2)
    put32(jt + 4 * 6, c2)

    # Build size records now that W0/H0 have new XPan / 21:9 sizes
    sz_recs = build_size_records(data, cfg)

    # Probe cave size & allocate free 0xFF cave
    probe_code, _, _ = assemble_cave(cfg['sec1_min'], data, cfg, icons, sz_recs)
    cave_addr = find_free_cave(
        data, len(probe_code),
        (cfg['sec1_min'], cfg['sec1_max']),
        (cfg['sec2_min'], cfg['sec2_max']),
        align=16,
    )
    code, sy, _ = assemble_cave(cave_addr, data, cfg, icons, sz_recs)
    assert len(code) == len(probe_code)
    assert data[off(cave_addr):off(cave_addr) + len(code)] == b'\xff' * len(code)
    data[off(cave_addr):off(cave_addr) + len(code)] = code
    print(f'[crop] cave 0x{cave_addr:08x}: {len(code)} B (end 0x{cave_addr + len(code):08x})')

    # Patch VR, RR, SR
    VR = cfg['vr']
    assert (u16(VR), u32(VR + 4), u16(VR + 12)) == (269, cfg['vlist'], 5)
    put32(VR + 4, sy['cr_vlist'])
    put16(VR + 12, 8)

    RR = cfg['rr']
    assert (u32(RR + 8), u16(RR + 12), u16(RR + 14)) == (cfg['rmap'], 6, 0xffff)
    pairs = [struct.unpack_from('<HH', data, off(cfg['rmap']) + 4 * i) for i in range(6)]
    assert pairs == [(1, 1), (3, 3), (2, 2), (4, 4), (9, 9), (10, 1)]
    pairs += [(5, 5), (6, 6), (7, 7)]
    data[off(sy['cr_rmap']):off(sy['cr_rmap']) + 36] = b''.join(struct.pack('<HH', *p) for p in pairs)
    put32(RR + 8, sy['cr_rmap'])
    put16(RR + 12, 9)

    SR = cfg['sr']
    assert (u16(SR), u16(SR + 2), u32(SR + 4), u32(SR + 8)) == (269, 5, cfg['sr_a'], cfg['sr_b'])
    for src, dst in ((cfg['sr_a'], sy['cr_stra']), (cfg['sr_b'], sy['cr_strb'])):
        ents = [bytearray(data[off(src) + 12 * i:off(src) + 12 * i + 12]) for i in range(5)]
        for k, v in enumerate((5, 6, 7)):
            e = bytearray(ents[0])
            struct.pack_into('<IHH', e, 0, v, 3, CR_IC0 + k)
            ents.append(e)
        data[off(dst):off(dst) + 96] = b''.join(ents)
    put16(SR + 2, 8)
    put32(SR + 4, sy['cr_stra'])
    put32(SR + 8, sy['cr_strb'])

    # SCP pic list
    assert u32(cfg['scp_ref_ptr']) == cfg['scp_list'] and u32(cfg['scp_ref_cnt']) == 5
    ents = [bytearray(data[off(cfg['scp_list']) + 12 * i:off(cfg['scp_list']) + 12 * i + 12]) for i in range(5)]
    for k, v in enumerate((5, 6, 7)):
        e = bytearray(ents[0])
        struct.pack_into('<IHH', e, 0, v, 3, CR_IC0 + k)
        ents.append(e)
    data[off(sy['cr_lst']):off(sy['cr_lst']) + 96] = b''.join(ents)
    put32(cfg['scp_ref_ptr'], sy['cr_lst'])
    put32(cfg['scp_ref_cnt'], 8)

    # Menu lists + IA screen name list
    for rec, lst, dst in cfg['menu_lists']:
        assert (u16(rec), u16(rec + 2), u32(rec + 4)) == (269, 6, lst)
        ents = [bytearray(data[off(lst) + 12 * i:off(lst) + 12 * i + 12]) for i in range(6)]
        for k, v in enumerate((5, 6, 7)):
            e = bytearray(ents[0])
            struct.pack_into('<IHH', e, 0, v, 4, CR_ST0 + k)
            ents.append(e)
        data[off(sy[dst]):off(sy[dst]) + 108] = b''.join(ents)
        put16(rec + 2, 9)
        put32(rec + 4, sy[dst])
    R = cfg['ia_rec']
    assert (u16(R), u16(R + 2), u32(R + 4), u32(R + 8)) == (0, 6, cfg['ia_title'], cfg['ia_list'])
    put16(R + 2, 9)
    put32(R + 8, sy['cr_ml0'])

    # Size text table (RT)
    RT = cfg['rt']
    assert struct.unpack_from('<5H', data, off(RT)) == (1, 3, 2, 4, 9)
    lists = []
    for k in range(NREC):
        a, e = u32(cfg['rec_table'] + 8 * k), {}
        while u32(a) != 128:
            e[u32(a)] = (u32(a + 4), u32(a + 8))
            a += 12
        lists.append(e)
    rows = []
    for r in range(11):
        key, *wh = struct.unpack_from('<11H', data, off(RT) + 10 + 22 * r)
        w, h = wh[:5], wh[5:]
        hit = [e for e in lists if e.get(1) == (w[0], h[0]) and e.get(3) == (w[1], h[1]) and 5 in e]
        assert hit, (key, w, h)
        ext = [hit[0][i] for i in (5, 6, 7)]
        rows.append(struct.pack('<17H', key, *w, *[x for x, _ in ext], *h, *[y for _, y in ext]))
    tab = struct.pack('<8H', 1, 3, 2, 4, 9, 5, 6, 7) + b''.join(rows)
    data[off(sy['cr_rtab']):off(sy['cr_rtab']) + len(tab)] = tab
    for a, rt_off in cfg['rt_ptrs']:
        assert u32(a) == RT + rt_off, hex(a)
        put32(a, sy['cr_rtab'] + (16 if rt_off else 0))
    for a, old_b, new_b in cfg['rt_bytes']:
        assert data[off(a)] == old_b, hex(a)
        data[off(a)] = new_b

    # Live view / playback switches
    for jt, c6, c7, n6, n7, _ in cfg['sw6']:
        assert (u32(jt + 24), u32(jt + 28)) == (c6, c7), hex(jt)
        put32(jt + 24, sy[n6])
        put32(jt + 28, sy[n7])
    for (jt, c6, c7, _), n6, n7 in ((cfg['lr'], 'cr_lr6', 'cr_lr7'), (cfg['oa'], 'cr_oa6', 'cr_oa7')):
        assert (u32(jt + 24), u32(jt + 28)) == (c6, c7), hex(jt)
        put32(jt + 24, sy[n6])
        put32(jt + 28, sy[n7])
    wjt, wx, wa, wb = cfg['wide_jt']
    assert [u32(wjt + 4 * k) for k in range(11)] == [wx, wa, wb, wb, wa, wa, wa, wa, wa, wa, wb]
    put32(wjt + 24, wb)
    put32(wjt + 28, wb)

    # Display area tables
    for t, (sw, sh) in cfg['disp_areas']:
        rows = [struct.unpack_from('<HH', data, off(t) + 4 * k) for k in range(11)]
        assert rows[0] == (0, 0) and rows[5:9] == [(0, 0)] * 4, hex(t)
        h4 = rows[1][1]
        new = {
            5: (2 * round(h4 * 5 / 4 / 2), h4),
            6: (sw, 2 * round(sw * 24 / 65 / 2)),
            7: (sw, 2 * round(sw * 9 / 21 / 2)),
        }
        for i, (w, h) in new.items():
            struct.pack_into('<HH', data, off(t) + 4 * i, w, h)

    # AF point grids
    for t, r43, r169 in cfg['af_grids']:
        rows = [struct.unpack_from('<HH', data, off(t) + 4 * k) for k in range(11)]
        assert rows[0] == (0, 0) and rows[1] == r43 and rows[3] == r169 and rows[5:9] == [(0, 0)] * 4
        for i, v in ((5, r43), (6, r169), (7, r169)):
            struct.pack_into('<HH', data, off(t) + 4 * i, *v)

    # Shooting screen frame boxes
    for t, w, r6, r7 in cfg['frame_boxes']:
        assert struct.unpack_from('<4H', data, off(t)) == (0, 0, 0, 0)
        for i, stock, (rw, rh) in ((6, r6, (65, 24)), (7, r7, (21, 9))):
            assert struct.unpack_from('<4H', data, off(t + 8 * i)) == stock, hex(t)
            h = 2 * round(w * rh / rw / 2)
            struct.pack_into('<4H', data, off(t + 8 * i), 0, w, (240 - h) // 2, (240 - h) // 2 + h)

    # Frame line styles FT (22, 26, 27, 29, 30, 31)
    FT = cfg['ft']
    assert [u32(FT + 20 * k) for k in range(24)] == list(range(8, 32))
    for sid, r in CR_FRAMES.items():
        e = FT + 20 * (sid - 8)
        assert bytes(data[off(e):off(e) + 20]) == struct.pack('<IIH4hH', sid, 0, 1, 0, 0, 0, 0, 0), sid
        data[off(e):off(e) + 20] = struct.pack('<IIH4hH', sid, 1, 1, *r, 0)

    # GV_SITES
    for a in cfg['gv_sites']:
        assert bytes(data[off(a):off(a) + 3]) == b'\x2c\x0d\x01', hex(a)
        c = next(c for c in range(a + 3, a + 12) if data[off(c)] == 0xdd)
        assert (c + struct.unpack_from('<i', data, off(c) + 1)[0]) & 0xffffffff == cfg['gv_fn'], hex(a)
        assert bytes(data[off(c) + 5:off(c) + 7]) == b'\xf0\x1c', hex(a)
        to = 'cr_gvl' if a in cfg['label_sites'] else 'cr_gvf' if a == cfg['frame_site'] else 'cr_gv'
        struct.pack_into('<i', data, off(c) + 1, sy[to] - c)

    # Patch hooks: hook_ic (6B), hook_str (6B? wait: mov d0,d2; call -> 1 + 5 = 6B), hook_cz1 (5B), hook_cz2 (5B), hook_cz3 (6B), hook_crg (6B)
    def patch_jmp(addr, target_sym, nbytes):
        assert nbytes >= 5
        blob = b'\xdc' + struct.pack('<i', sy[target_sym] - addr) + b'\xcb' * (nbytes - 5)
        data[off(addr):off(addr) + nbytes] = blob

    patch_jmp(cfg['hook_ic'], 'cr_ic', 6)
    patch_jmp(cfg['hook_str'], 'cr_str', 6)
    patch_jmp(cfg['hook_cz1'][0], 'cr_za1', 5)
    patch_jmp(cfg['hook_cz2'][0], 'cr_za2', 5)
    patch_jmp(cfg['hook_cz3'][0], 'cr_szr', 6)
    patch_jmp(cfg['hook_crg'][0], 'cr_spec', 6)

    # Update Section 1 / Section 2 end word
    cave_end = cave_addr + len(code)
    if cfg['sec1_min'] <= cave_addr < cfg['sec1_max']:
        cur_end1 = u32(cfg['end1'])
        new_end1 = max(cur_end1, (cave_end + 0xFF) & ~0xFF)
        assert new_end1 <= cfg['sec1_max'], f'Section 1 overflow: 0x{new_end1:08x}'
        put32(cfg['end1'], new_end1)
        print(f'[crop] section end word 1: 0x{cur_end1:08x} -> 0x{new_end1:08x}')
    elif cfg['sec2_min'] <= cave_addr < cfg['sec2_max']:
        cur_end2 = u32(cfg['end2'])
        new_end2 = max(cur_end2, (cave_end + 0xFF) & ~0xFF)
        assert new_end2 <= cfg['sec2_max'], f'Section 2 overflow: 0x{new_end2:08x}'
        put32(cfg['end2'], new_end2)
        print(f'[crop] section end word 2: 0x{cur_end2:08x} -> 0x{new_end2:08x}')

    print(f'[crop] applied 5:4 / XPan (65:24) / 21:9 + live view frame lines for {target}')
    return bytes(data)
