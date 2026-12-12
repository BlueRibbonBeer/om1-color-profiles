#!/usr/bin/env python3
"""Build e14p-ccwheel-5p-main.bin from e14p-base-main.bin.

Combines:
  1. Picture-mode table extensions (A..K, ported from cp_build.py) for NEW = [54, 55, 56, 57]:
     - 54: Color Profile 1 (0x0abd), D111 record {9, 0, 0, 1, 0}
     - 55: Color Profile 2 (0x0abe), D111 record {9, 0, 0, 2, 0}
     - 56: Color Profile 3 (0x0abf), D111 record {9, 0, 0, 3, 0}
     - 57: Myset4          (0x0168), D111 record {9, 0, 0, 0, 1}
  2. Left-bar selector + Sharpness/Contrast tables (H2/H3) at 0x603106e0 + H3 dial reversals.
  3. CCWheel-5P 15 hook sites + .text code cave at 0x6030f05b + 1.5x C3D OpenVG wheel patches.
"""
import argparse
import hashlib
import json
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OMS = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, OMS)
sys.path.insert(0, os.path.join(OMS, 'tools', 'color-profile'))
import e146_pmode_map as M

SRC = os.path.join(OMS, 'out-fs1', 'e14p-base-main.bin')
DST = os.path.join(OMS, 'out-fs1', 'e14p-ccwheel-5p-main.bin')
BDIR = os.path.join(HERE, 'build')

BASE = 0x60021020
BODY = 0x1ffffc0
SRC_SHA = '9c43cf0ff5ef7a97'

CAVE = 0x6030f05b
DATA_CAVE, DATA_CAVE_LEN = 0x603106e0, 3776
END1 = 0x60045f05
END1_OLD, END1_NEW = 0x6030d000, 0x60349990
END2 = 0x60045f0d
SEC1_MIN, SEC1_MAX = 0x6030d000, 0x6034d000
SEC2_MIN, SEC2_MAX = 0x606f7000, 0x60710000

NEW = [54, 55, 56, 57]
RECS_NEW = {
    54: (9, 0, 0, 2, 0),
    55: (9, 0, 0, 3, 0),
    56: (9, 0, 0, 1, 1),
    57: (9, 0, 0, 2, 1),
}
TEXT = {
    54: 0x0abd,  # Color Profile 1
    55: 0x0abe,  # Color Profile 2
    56: 0x0abf,  # Color Profile 3
    57: 0x0168,  # Myset4
}

JUMP, JUMP_N = 0x61502574, 54
T_SHARP, T_CONTRAST = 0x61505630, 0x61505690
T_SHARP_N = T_CONTRAST_N = 6
TAB_B, TAB_B_N = 0x614fd0d8, 139
TAB_C, TAB_C_N = 0x614fd39a, 187

COLOR5P_SHARP = {21: 969, 54: 903, 55: 904, 56: 905, 57: 968}
COLOR5P_CONTRAST = {21: 972, 54: 906, 55: 907, 56: 908, 57: 971}
H2_NEW_IDS = [903, 904, 905, 906, 907, 908, 968, 969, 971, 972]

H3_ARRAYS = [
    (0x605fc548, 2, (903, 904, 905)),
    (0x605fc55c, 2, (906, 907, 908)),
    (0x605fc552, 2, (968, 969, 970)),
    (0x605fc566, 2, (971, 972, 973)),
]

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
    0x603f6932: ('hookRefresh',     bytes.fromhex('dd8b2bffffa00c')),
    0x603e7f33: ('hookPostWrite',   bytes.fromhex('bf00c80d2318')),
    0x611aed43: ('hookCtor5028',    bytes.fromhex('dd1cca9cff0004')),
}


def _check_sources_freshness(sources_sha):
    for fn, expected_sha in sources_sha.items():
        p = os.path.join(HERE, fn)
        if os.path.isfile(p):
            got = hashlib.sha256(open(p, 'rb').read()).hexdigest()
            if got != expected_sha:
                print(f'[warn] {fn} modified since prebuilt.json was generated; re-run asm_ccwheel_5p.sh to rebuild hooks')


def load_artifacts(use_prebuilt=False):
    sym_file = os.path.join(BDIR, 'symbols.txt')
    text_file = os.path.join(BDIR, 'text.bin')
    rel_file = os.path.join(BDIR, 'relocs.json')
    if not use_prebuilt and os.path.isfile(sym_file) and os.path.isfile(text_file):
        syms = {}
        with open(sym_file, encoding='utf-8') as f:
            for line in f:
                parts = line.strip().split()
                if len(parts) >= 3:
                    syms[parts[2]] = int(parts[0], 16)
        secs = {'text': open(text_file, 'rb').read()}
        for _, (sec, _) in SITES.items():
            secs[sec] = open(os.path.join(BDIR, sec + '.bin'), 'rb').read()
        base_cave, relocs = CAVE, []
        if os.path.isfile(rel_file):
            rmeta = json.load(open(rel_file, encoding='utf-8'))
            base_cave = int(rmeta['base_cave'], 0)
            relocs = rmeta['relocs']
        return syms, secs, base_cave, relocs

    pre_file = os.path.join(HERE, 'prebuilt.json')
    if not os.path.isfile(pre_file):
        raise SystemExit(f'Missing both {BDIR} and {pre_file}')
    print('[info] loading prebuilt hook blobs from prebuilt.json')
    doc = json.load(open(pre_file, encoding='utf-8'))
    _check_sources_freshness(doc.get('sources_sha256', {}))
    syms = {k: int(v, 0) if isinstance(v, str) else int(v) for k, v in doc['symbols'].items()}
    secs = {k: bytes.fromhex(v) for k, v in doc['sections'].items()}
    base_cave = int(doc.get('base_cave', hex(CAVE)), 0)
    relocs = doc.get('relocs', [])
    return syms, secs, base_cave, relocs


def find_free_cave(data, size, preferred_addr, align=4, mod_phase=0, reserved=()):
    """Find a free 0xFF-filled ROM cave without overlapping reserved intervals."""
    def overlaps(a, b):
        return any(not (b <= rs or a >= re_) for rs, re_ in reserved)

    def is_free(a):
        if a < BASE or a + size > BASE + len(data) or overlaps(a, a + size):
            return False
        o = a - BASE
        return data[o:o + size] == b'\xff' * size

    if preferred_addr % align == mod_phase and is_free(preferred_addr):
        return preferred_addr

    for rlo, rhi in ((SEC1_MIN, SEC1_MAX), (SEC2_MIN, SEC2_MAX)):
        sub = data[rlo - BASE:rhi - BASE]
        for m in re.finditer(rb'\xff+', sub):
            run_lo = rlo + m.start()
            run_hi = rlo + m.end()
            cand = run_lo + ((mod_phase - (run_lo % align)) % align)
            while cand + size <= run_hi:
                hit = False
                for rs, re_ in reserved:
                    if not (cand + size <= rs or cand >= re_):
                        cand = re_ + ((mod_phase - (re_ % align)) % align)
                        hit = True
                        break
                if not hit:
                    return cand
    raise SystemExit(f'No free {size}-byte 0xFF cave in ROM sections 1/2 (align={align}, phase={mod_phase})')


def relocate_artifacts(syms, secs, base_cave, new_cave, relocs):
    """Shift .text cave and update all 32-bit relocations + symbols."""
    if new_cave == base_cave:
        return syms, secs
    if not relocs:
        raise SystemExit('Cannot relocate .text cave: relocation table missing (re-run asm_ccwheel_5p.sh).')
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


def build_pmode_extensions(img):
    """Port of cp_build.py groups A..K for NEW = [54, 55, 56, 57] (NE = 44)."""
    NV, NE, INS = M.N_MODES, M.N_MODES + len(NEW), M.INS
    NN = len(NEW)
    LBL_ROWS = 67
    AV1, AV1_N = 0x605cebfc, 53
    PM_CAR = 0x614fe7f0
    MASKS = (0x605aefdc, 0x605af07c, 0x605af11c, 0x605af1bc, 0x605af25c)
    FOCUS_STACKING = 1356

    def R(a, n):
        return img[a - BASE:a - BASE + n]

    def u32(a):
        return struct.unpack_from('<I', R(a, 4))[0]

    def rows(addr, n, fmt):
        s = struct.calcsize(fmt)
        return [struct.unpack_from(fmt, R(addr, n * s), k * s) for k in range(n)]

    def want(a, hexbytes):
        got = R(a, len(bytes.fromhex(hexbytes))).hex()
        if got != hexbytes:
            raise SystemExit(f'code site {hex(a)} is {got}, expected {hexbytes}')

    r111, v111, nb, st = M.desc_record(img, 111)
    r504, v504, _, _ = M.desc_record(img, 504)
    r505, v505, _, _ = M.desc_record(img, 505)
    assert ((r111, v111), (r504, v504), (r505, v505)) == ((M.D111['rec'], M.D111['val']), (M.D504['rec'], M.D504['val']), (M.D505['rec'], M.D505['val']))
    assert nb == NV * 64 and st == 64
    assert R(r111, 2560) == R(r504, 2560) == R(r505, 2560)
    assert R(v111, 160) == R(v504, 160) == R(v505, 160)
    vals = list(struct.unpack('<%dI' % NV, R(v111, 4 * NV)))
    assert vals == M.VALUES and vals[-1] == 63 and not any(v in vals for v in NEW)
    recs = [R(r111 + 64 * i, 64) for i in range(NV)]
    assert struct.unpack('<4I', recs[vals.index(M.V_COLOR_CREATOR)][:16]) == (9, 0, 0, 0)
    assert struct.unpack_from('<17H', R(M.GROUP_111, 34)) == M.GROUP_111_WORDS

    assert R(M.LBL_TABLE, 8 * LBL_ROWS) == R(M.LBL2, 8 * LBL_ROWS)
    lbl = rows(M.LBL_TABLE, LBL_ROWS, '<II')
    assert [r[0] for r in lbl[:INS]] == vals[:INS] and lbl[INS] == (0x016a0001, 0xa75) and lbl[66] == (63, 0xd11)
    lbl3 = rows(M.LBL3, LBL_ROWS, '<II')
    assert [r[0] for r in lbl3[:NV]] == vals and lbl3[NV] == (0x0801, 11198)
    assert u32(0x6122009b) == M.LBL3
    want(0x611c5ed8, 'fcdeb4c251618a43')
    want(0x611c9f32, 'fcdea4ef51618a43')
    want(0x61220097, '582cfcddf46557618543dd74')
    want(0x612200dd, 'a000fcdef46557618a43ccb6')
    want(0x61220186, 'fcdef46557618a43')

    PAGE = []
    for desc_site, tbl in M.PM_PAGE:
        assert R(desc_site, 4) == struct.pack('<HH', 111, NV) and u32(desc_site + 4) == tbl
        assert struct.unpack('<HH', R(desc_site + 8, 4)) == (0x60c, 13) and u32(desc_site + 12) == tbl + 12 * NV
        pat = struct.pack('<HHIHHI', 111, NV, tbl, 0x60c, 13, tbl + 12 * NV)
        desc_sites, pos = [], 0
        while True:
            idx = img.find(pat, pos)
            if idx < 0:
                break
            desc_sites.append(BASE + idx)
            pos = idx + 1
        assert desc_site in desc_sites
        if len(desc_sites) > 1:
            extra = [hex(x) for x in desc_sites if x != desc_site]
            print(f'PM_PAGE 0x{tbl:08x}: updating {len(desc_sites)} descriptors (relocated: {extra})')
        pr = rows(tbl, NV, '<3I')
        assert [r[0] for r in pr] == vals
        PAGE.append((desc_sites, tbl, pr))
    want(0x614f0418, '6f00280030db4e610c060d00')
    want(0x6154c174, '6f002800849c54610c060d00')

    assert u32(M.PTBL_DESC) == 111 and u32(M.PTBL_DESC + 4) == M.PTBL_DESC_SHARED
    PTBL = []
    text_of = dict(lbl[:INS] + [lbl[66]])
    for k, (tbl, kind) in enumerate(M.PTBL):
        assert struct.unpack('<II', R(M.PTBL_DESC + 8 + 12 * k, 8)) == (tbl, NV)
        t = rows(tbl, NV, '<IHHI')
        assert [r[0] for r in t] == vals and len({(r[1], r[3]) for r in t}) == 1
        if kind == 'label':
            assert [r[2] for r in t] == [text_of[v] for v in vals]
        PTBL.append((tbl, kind, t))
    want(M.PTBL_DESC, '6f000000b4825161ec8251612800000000000000708651612800000000000000ec8951612800000007000000')

    car = rows(M.CAR_TABLE, NV, '<5I')
    assert [c[1] for c in car] == vals
    pm = rows(PM_CAR, NV, '<5I')
    assert [r[0] for r in pm] == vals
    for psite in M.CAR_SCP_PTRS:
        assert u32(psite) == M.CAR_TABLE
    for psite, off in M.CAR_SCP_PTRS_OFF:
        assert u32(psite) == M.CAR_TABLE + off
    assert u32(M.CAR_SCP_LAST) == M.CAR_TABLE + (NV - 1) * 20
    want(0x611b7668, 'fcdc2c6c5061')
    want(0x611b76ba, 'fcdc2c6c5061')
    want(0x611b762b, 'fcdf386c5061')
    want(0x611b7d55, 'fcdf346f5061')
    for csite, op in zip(M.CAR_SCP_COUNTS, (0xaa, 0xaa, 0xa0, 0xa0)):
        assert R(csite, 2) == bytes([op, 40])
    assert R(M.CAR_SCP_LAST_INDEX, 2) == bytes([0x8a, NV - 1])
    for psite in M.CAR_PM_PTRS:
        assert u32(psite) == PM_CAR
    for psite, off in M.CAR_PM_PTRS_OFF:
        assert u32(psite) == PM_CAR + off
    assert R(M.CAR_PM_COUNT, 2) == bytes([0x8a, 40])

    av1 = rows(AV1, AV1_N, '<II')
    av_of = dict(av1)
    assert len(av_of) == AV1_N and all(v in av_of for v in vals) and not any(v in av_of for v in NEW)
    assert [r[0] for r in rows(M.AVAIL2, NV, '<II')] == vals
    assert [r[0] for r in rows(M.ICON_TABLE, NV, '<II')] == vals
    for psite, csite in M.ICON_DESC:
        assert u32(psite) == M.ICON_TABLE and u32(csite) == NV
    want(0x61601bb4, '285d37600d000000f8010000')
    want(0x61601c64, 'f90100008815606128000000')
    want(0x603f3d14, 'fcd0fceb5c60')
    want(0x603f3d27, 'af35')
    want(0x612b6ce3, 'fcdde80f60618028')
    assert R(M.AVAIL2_COUNT, 2) == bytes([0x80, NV])
    assert u32(0x603f3d16) == AV1 and u32(M.AVAIL2_PTR) == M.AVAIL2
    for site in (0x611a3bab, 0x611a3bbf, 0x611a3e54, 0x611a64cd):
        assert R(site, 1) == b'\x28'
    AVAIL = {v: av_of[M.V_COLOR_CREATOR] for v in NEW}

    clauses = {}
    for mp in MASKS:
        assert [p[0] for p in rows(mp, NV, '<HH')] == vals
        needle, j = struct.pack('<I', mp), 0
        while True:
            j = img.find(needle, j)
            if j < 0:
                break
            ca = j + BASE - 8
            cp, cn, rid, mp2, mn, z = struct.unpack('<IHHIHH', R(ca, 16))
            if mp2 == mp and mn == NV and 0 < cn <= 32 and 0x60221020 <= cp < 0x62020fe0:
                assert ca not in clauses
                clauses[ca] = (cp, cn, mp)
            j += 1
    assert len(clauses) == 27

    def extend_mask(pairs, fs):
        d = dict(pairs)
        o = list(pairs[:INS])
        for v in NEW:
            ref = M.V_COLOR_CREATOR
            o.append((v, 1 if fs else (v if d[ref] == ref else d[ref])))
        return o + list(pairs[INS:])

    FREED = [
        [M.D504['rec'], M.D505['rec'] + 2560, 'A', '504/505 record copies'],
        [M.D504['val'], M.D505['val'] + 160, 'A', '504/505 value copies'],
        [M.D111['rec'], M.D111['rec'] + 2560, 'A', '111 old record table'],
        [0x605aefdc, 0x605aefdc + 160, 'B', 'old rule mask 1'],
        [0x605af07c, 0x605af2fc, 'B', 'old rule masks 2-5'],
        [M.LBL_TABLE, M.LBL_TABLE + 8 * LBL_ROWS, 'C', 'old label table 1'],
        [M.LBL2, M.LBL2 + 8 * LBL_ROWS, 'C', 'old label table 2'],
        [M.LBL3, M.LBL3 + 8 * LBL_ROWS, 'C', 'old label table 3'],
        [M.CAR_TABLE, M.CAR_TABLE + 20 * NV, 'D', 'old SCP carousel'],
        [PM_CAR, PM_CAR + 20 * NV, 'E', 'old PM carousel'],
        *[[tbl, tbl + 12 * NV, 'F', 'old PM page table'] for _, tbl in M.PM_PAGE],
        [AV1, AV1 + 8 * AV1_N, 'H', 'old availability table'],
        [M.AVAIL2, M.AVAIL2 + 8 * NV, 'H', 'old availability table 2'],
        *[[tbl, tbl + 12 * NV, 'J', f'old page table ({kind})'] for tbl, kind in M.PTBL],
        [M.ICON_TABLE, M.ICON_TABLE + 8 * NV, 'K', 'old icon table'],
    ]
    FREED0 = [(lo, hi, g, what) for lo, hi, g, what in FREED]

    edits = {}

    def put(data_bytes, what):
        best = None
        for r in FREED:
            a = (r[0] + 3) & ~3
            if a + len(data_bytes) <= r[1]:
                slack = r[1] - a - len(data_bytes)
                if best is None or slack < best[0]:
                    best = (slack, r, a)
        if best is None:
            raise SystemExit(f'no space for {what} ({len(data_bytes)} B)')
        _, r, a = best
        edits[a] = data_bytes
        r[0] = a + len(data_bytes)
        return a

    def set_u32(a, v):
        edits[a] = struct.pack('<I', v)

    # Group A: update 21 (Color Creator) to {9,0,0,1,0} and add 54..57 with unique (902, 967) pairs
    recs_base = list(recs)
    recs_base[vals.index(M.V_COLOR_CREATOR)] = struct.pack('<5I', 9, 0, 0, 1, 0) + bytes(44)
    new_recs = recs_base[:INS] + [struct.pack('<5I', *RECS_NEW[v]) + bytes(44) for v in NEW] + recs_base[INS:]
    rec_addr = put(b''.join(new_recs), 'records 44x64B')
    val_addr = put(struct.pack('<%dI' % NE, *(vals[:INS] + NEW + vals[INS:])), 'value list 44')
    for sid in (111, 504, 505):
        for i in range(M.DESC_N):
            if struct.unpack_from('<H', img, M.DESC_DB - BASE + 20 * i)[0] == sid:
                edits[M.DESC_DB + 20 * i + 4] = struct.pack('<IIH', rec_addr, val_addr, NE * 64)
                break
        else:
            raise SystemExit(f'descriptor {sid} not found')

    # Group B
    masks = {}
    for ca, (cp, cn, mp) in sorted(clauses.items()):
        conds = [struct.unpack_from('<HH', R(cp + 4 * t, 4)) for t in range(cn)]
        blob = b''.join(struct.pack('<HH', *p) for p in extend_mask(rows(mp, NV, '<HH'), FOCUS_STACKING in [c[0] for c in conds if c[1] == 1]))
        if blob not in masks:
            masks[blob] = put(blob, 'rule mask 44 pairs')
        edits[ca + 8] = struct.pack('<IH', masks[blob], NE)

    # Group G
    edits[M.GROUP_111] = struct.pack('<7H', 111, 111, 1710, 361, M.CC2_SELECT, M.MONO_SELECT, 3200)

    # Group C
    lbl_blob = b''.join(struct.pack('<II', *r) for r in lbl) + b''.join(struct.pack('<II', v, TEXT[v]) for v in NEW)
    lbl_addr = put(lbl_blob, 'label tables 1+2, 71 rows')
    art_of = dict(lbl3[:NV])
    lbl3_blob = b''.join(struct.pack('<II', *r) for r in lbl3) + b''.join(struct.pack('<II', v, art_of[M.V_COLOR_CREATOR]) for v in NEW)
    lbl3_addr = put(lbl3_blob, 'label table 3, 71 rows')
    for psite, csite in M.LBL_SITES:
        set_u32(psite, lbl3_addr if psite in (0x6122009b, 0x612200e1, 0x61220188) else lbl_addr)
        edits[csite] = bytes([LBL_ROWS + NN])

    # Group D
    scp = car[:INS] + [(0, v, 0, 0, AVAIL[v]) for v in NEW] + car[INS:]
    scp_addr = put(b''.join(struct.pack('<5I', *c) for c in scp), 'SCP carousel 44x20B')
    for psite in M.CAR_SCP_PTRS:
        set_u32(psite, scp_addr)
    for psite, off in M.CAR_SCP_PTRS_OFF:
        set_u32(psite, scp_addr + off)
    set_u32(M.CAR_SCP_LAST, scp_addr + (NE - 1) * 20)
    edits[M.CAR_SCP_LAST_INDEX + 1] = bytes([NE - 1])
    for csite in M.CAR_SCP_COUNTS:
        edits[csite + 1] = bytes([NE])

    # Group E
    pm_new = pm[:INS] + [(v, AVAIL[v], v, 0, 0) for v in NEW] + pm[INS:]
    pm_addr = put(b''.join(struct.pack('<5I', *r) for r in pm_new), 'PM carousel 44x20B')
    for psite in M.CAR_PM_PTRS:
        set_u32(psite, pm_addr)
    for psite, off in M.CAR_PM_PTRS_OFF:
        set_u32(psite, pm_addr + off)
    edits[M.CAR_PM_COUNT + 1] = bytes([NE])

    # Group F
    for desc_sites, tbl, pr in PAGE:
        icon_of = {r[0]: r[1] for r in pr}
        new_page = pr[:INS] + [(v, icon_of[M.V_COLOR_CREATOR], pr[0][2]) for v in NEW] + pr[INS:]
        page_addr = put(b''.join(struct.pack('<3I', *r) for r in new_page), 'PM page table 44x12B')
        for ds in desc_sites:
            edits[ds + 2] = struct.pack('<H', NE)
            set_u32(ds + 4, page_addr)

    # Group H
    av_new = av1 + [(v, AVAIL[v]) for v in NEW]
    av_addr = put(b''.join(struct.pack('<II', *r) for r in av_new), 'avail1 57x8B')
    set_u32(0x603f3d16, av_addr)
    edits[0x603f3d28] = bytes([len(av_new)])
    av2_new = rows(M.AVAIL2, NV, '<II')
    av2_new = av2_new[:INS] + [(v, AVAIL[v]) for v in NEW] + av2_new[INS:]
    av2_addr = put(b''.join(struct.pack('<II', *r) for r in av2_new), 'avail2 44x8B')
    set_u32(M.AVAIL2_PTR, av2_addr)
    edits[M.AVAIL2_COUNT + 1] = bytes([NE])

    # Group I
    for site in (0x611a3bab, 0x611a3bbf, 0x611a3e54, 0x611a64cd):
        edits[site] = bytes([NE])

    # Group J
    for k, (tbl, kind, t) in enumerate(PTBL):
        src = {r[0]: r for r in t}
        new_t = t[:INS] + [(v, t[0][1], TEXT[v] if kind == 'label' else src[M.V_COLOR_CREATOR][2], t[0][3]) for v in NEW] + t[INS:]
        addr = put(b''.join(struct.pack('<IHHI', *r) for r in new_t), f'page table ({kind}) 44x12B')
        set_u32(M.PTBL_DESC + 8 + 12 * k, addr)
        edits[M.PTBL_DESC + 12 + 12 * k] = struct.pack('<I', NE)

    # Group K
    icon_of = {r[0]: r[1] for r in rows(M.ICON_TABLE, NV, '<II')}
    icon_new = rows(M.ICON_TABLE, NV, '<II')
    icon_new = icon_new[:INS] + [(v, icon_of[M.V_COLOR_CREATOR]) for v in NEW] + icon_new[INS:]
    icon_addr = put(b''.join(struct.pack('<II', *r) for r in icon_new), 'icon table 44x8B')
    for psite, csite in M.ICON_DESC:
        set_u32(psite, icon_addr)
        edits[csite] = struct.pack('<I', NE)

    # Dangling pointer audit into FREED regions
    spans = sorted((a, a + len(v)) for a, v in edits.items())

    def covered(site):
        return any(a <= site and site + 4 <= b for a, b in spans)

    def references_into(lo, hi):
        found, dot = [], re.DOTALL
        for page in range(lo >> 16, ((hi - 1) >> 16) + 1):
            a = lo if page == lo >> 16 else page << 16
            b = hi if page == (hi - 1) >> 16 else (page + 1) << 16
            high = bytes([page & 0xff, (page >> 8) & 0xff])
            for b1 in range((a >> 8) & 0xff, (((b - 1) >> 8) & 0xff) + 1):
                for m in re.finditer(b'.' + re.escape(bytes([b1]) + high), img, dot):
                    o = m.start()
                    if lo <= struct.unpack_from('<I', img, o)[0] < hi and not lo <= o + BASE < hi:
                        found.append(o + BASE)
        return found

    left = []
    for lo, hi, g, what in FREED0:
        for site in references_into(lo, hi):
            if covered(site) or site in M.COINCIDENCES:
                continue
            left.append(f'{hex(site)} -> {hex(lo)} ({what})')
    if left:
        raise SystemExit(f'{len(left)} unmapped pointers into freed tables: {left[:6]}')

    print(f'PM extensions (A..K): NE={NE}, {len(edits)} edits, records=0x{rec_addr:08x}, values=0x{val_addr:08x}, 0 unmapped refs')
    return edits


def main(src_path=None, dst_path=None, use_prebuilt=False):
    src = src_path or SRC
    dst = dst_path or DST
    syms, secs, base_cave, relocs = load_artifacts(use_prebuilt=use_prebuilt)

    raw = open(src, 'rb').read()
    sha = hashlib.sha256(raw).hexdigest()
    if len(raw) != BODY:
        raise SystemExit(f'unexpected base image length: len={len(raw)} != {BODY}')
    cur_end1 = struct.unpack_from('<I', raw, END1 - BASE)[0]
    cur_end2 = struct.unpack_from('<I', raw, END2 - BASE)[0]
    if not (SEC1_MIN <= cur_end1 <= SEC1_MAX):
        raise SystemExit(f'section end word 1 (0x{cur_end1:08x}) outside E14P bounds 0x{SEC1_MIN:08x}..0x{SEC1_MAX:08x}')
    if not (SEC2_MIN <= cur_end2 <= SEC2_MAX):
        raise SystemExit(f'section end word 2 (0x{cur_end2:08x}) outside E14P bounds 0x{SEC2_MIN:08x}..0x{SEC2_MAX:08x}')
    if sha.startswith(SRC_SHA):
        print(f'[ok] base image matches official E14P reference ({sha[:16]}...)')
    else:
        print(f'[ok] derived E14P base image ({sha[:16]}..., END1=0x{cur_end1:08x}, END2=0x{cur_end2:08x})')

    pm_edits = build_pmode_extensions(raw)
    data = bytearray(raw)

    # 1. Picture mode A..K edits
    for addr, val in pm_edits.items():
        o = addr - BASE
        data[o:o + len(val)] = val

    # 2. Allocate DATA_CAVE (preferred 0x603106e0) and .text cave (preferred 0x6030f05b) dynamically
    modes5 = [21, 54, 55, 56, 57]

    def build_h2_blob(data_cave_addr, stub_addr):
        blob = bytearray()
        where = {}

        def put_data(key, dbytes, align=4):
            while len(blob) % align:
                blob.append(0)
            where[key] = data_cave_addr + len(blob)
            blob.extend(dbytes)

        jump = [struct.unpack_from('<I', raw, JUMP - BASE + 4 * i)[0] for i in range(JUMP_N)]
        jump += [stub_addr] * len(NEW)
        jump[21] = stub_addr
        put_data('jump', b''.join(struct.pack('<I', v) for v in jump))

        def pairs(base, n):
            return [struct.unpack_from('<II', raw, base - BASE + 8 * i) for i in range(n)]

        def u16s(base, n):
            return list(struct.unpack_from('<%dH' % n, raw, base - BASE))

        put_data('sharp', b''.join(struct.pack('<II', *p) for p in pairs(T_SHARP, T_SHARP_N) + [(m, COLOR5P_SHARP[m]) for m in modes5]))
        put_data('contrast', b''.join(struct.pack('<II', *p) for p in pairs(T_CONTRAST, T_CONTRAST_N) + [(m, COLOR5P_CONTRAST[m]) for m in modes5]))
        c_old = u16s(TAB_C, TAB_C_N)
        b_old = u16s(TAB_B, TAB_B_N)
        if any(i in c_old or i in b_old for i in H2_NEW_IDS):
            raise SystemExit('duplicate ID in tabB/tabC')
        put_data('tabC', struct.pack('<%dH' % (TAB_C_N + len(H2_NEW_IDS)), *(c_old + H2_NEW_IDS)), 2)
        put_data('tabB', struct.pack('<%dH' % (TAB_B_N + len(H2_NEW_IDS)), *(b_old + H2_NEW_IDS)), 2)
        return blob, where

    probe_blob, _ = build_h2_blob(DATA_CAVE, 0)
    data_cave_addr = find_free_cave(data, len(probe_blob), DATA_CAVE, align=4, mod_phase=DATA_CAVE % 4)
    text_cave_addr = find_free_cave(
        data,
        len(secs['text']),
        base_cave,
        align=16,
        mod_phase=base_cave % 16,
        reserved=[(data_cave_addr, data_cave_addr + len(probe_blob))],
    )
    if text_cave_addr != base_cave:
        print(f'[reloc] 0x{base_cave:08x} occupied; relocating .text cave -> 0x{text_cave_addr:08x}')
        syms, secs = relocate_artifacts(syms, secs, base_cave, text_cave_addr, relocs)

    slot2_id_tab = syms['slot2_id_tab']
    stub_color5p = syms['stub_color5p']

    blob, where = build_h2_blob(data_cave_addr, stub_color5p)
    assert len(blob) == len(probe_blob)
    data[data_cave_addr - BASE:data_cave_addr - BASE + len(blob)] = blob
    print(f'H2 data cave 0x{data_cave_addr:08x}: {len(blob)} B (end 0x{data_cave_addr + len(blob):08x}, stub_color5p=0x{stub_color5p:08x})')

    patch_exact(data, 0x611ae228, bytes.fromhex('a035'), bytes.fromhex('a039'), 'pm_row_cmp_57')
    patch_exact(data, 0x611ae22f, struct.pack('<I', JUMP), struct.pack('<I', where['jump']), 'pm_row_jump_ptr')
    patch_exact(data, 0x611b381a, struct.pack('<I', T_SHARP), struct.pack('<I', where['sharp']), 'sharp_tbl_ptr')
    patch_exact(data, 0x611b382c, bytes([T_SHARP_N]), bytes([T_SHARP_N + len(modes5)]), 'sharp_tbl_n')
    patch_exact(data, 0x611b387c, struct.pack('<I', T_CONTRAST), struct.pack('<I', where['contrast']), 'contrast_tbl_ptr')
    patch_exact(data, 0x611b388e, bytes([T_CONTRAST_N]), bytes([T_CONTRAST_N + len(modes5)]), 'contrast_tbl_n')
    patch_exact(data, 0x611a282d, struct.pack('<I', TAB_B), struct.pack('<I', where['tabB']), 'tabB_ptr')
    patch_exact(data, 0x611a2843, struct.pack('<H', TAB_B_N), struct.pack('<H', TAB_B_N + len(H2_NEW_IDS)), 'tabB_n')
    patch_exact(data, 0x611a2874, struct.pack('<I', TAB_C), struct.pack('<I', where['tabC']), 'tabC_ptr')
    patch_exact(data, 0x611a28d5, struct.pack('<H', TAB_C_N), struct.pack('<H', TAB_C_N + len(H2_NEW_IDS)), 'tabC_n')

    # H3 allowed array reversals for 903..908, 968..973
    for addr, esize, ids in H3_ARRAYS:
        fmt = '<5h'
        old = list(struct.unpack_from(fmt, data, addr - BASE))
        assert old == [-2, -1, 0, 1, 2], f'0x{addr:08x}: unexpected {old}'
        rev = list(reversed(old))
        struct.pack_into(fmt, data, addr - BASE, *rev)
        print(f'0x{addr:08x} (H3 {ids}): {old} -> {rev}')

    # 3. 15 Hook sites
    for addr, (sec, stock) in sorted(SITES.items()):
        hblob = secs[sec]
        if len(hblob) != len(stock):
            raise SystemExit(f'{sec}: {len(hblob)} != {len(stock)}')
        o = addr - BASE
        if bytes(data[o:o + len(stock)]) != stock:
            raise SystemExit(f'0x{addr:08x} ({sec}) mismatch: {bytes(data[o:o + len(stock)]).hex()}')
        data[o:o + len(stock)] = hblob
        print(f'0x{addr:08x} ({sec}): {stock.hex()} -> {hblob.hex()}')

    # 4. .text cave at text_cave_addr
    code = secs['text']
    c = text_cave_addr - BASE
    assert data[c:c + len(code)] == b'\xff' * len(code)
    data[c:c + len(code)] = code
    print(f'.text cave 0x{text_cave_addr:08x}: {len(code)} B (end 0x{text_cave_addr + len(code):08x})')

    # 5. C3D wheel data patches (from ccwheel-b)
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

    # 6. Section 1 & 2 end words
    sec1_ends = [a + sz for a, sz in ((data_cave_addr, len(blob)), (text_cave_addr, len(code))) if SEC1_MIN <= a < SEC1_MAX]
    sec2_ends = [a + sz for a, sz in ((data_cave_addr, len(blob)), (text_cave_addr, len(code))) if SEC2_MIN <= a < SEC2_MAX]
    if sec1_ends:
        sec1_used = max(sec1_ends)
        if cur_end1 == END1_OLD and sec1_used <= END1_NEW:
            new_end1 = END1_NEW
        else:
            new_end1 = max(cur_end1, (sec1_used + 0xFF) & ~0xFF)
        assert new_end1 <= SEC1_MAX, f'Section 1 end overflow: 0x{new_end1:08x}'
        struct.pack_into('<I', data, END1 - BASE, new_end1)
        print(f'section end word 1: 0x{cur_end1:08x} -> 0x{new_end1:08x}')
    if sec2_ends:
        sec2_used = max(sec2_ends)
        new_end2 = max(cur_end2, (sec2_used + 0xFF) & ~0xFF)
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
    ap = argparse.ArgumentParser(description='Patch e14p-base-main.bin into e14p-ccwheel-5p-main.bin')
    ap.add_argument('--base', default=SRC, help='Path to descrambled base main block (e14p-base-main.bin)')
    ap.add_argument('--out', default=DST, help='Path to output patched main block')
    ap.add_argument('--prebuilt', action='store_true', help='Force loading hook blobs from prebuilt.json')
    return ap.parse_args(argv)


if __name__ == '__main__':
    args = parse_args()
    main(args.base, args.out, use_prebuilt=args.prebuilt)
