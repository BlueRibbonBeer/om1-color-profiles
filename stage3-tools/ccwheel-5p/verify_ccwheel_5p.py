"""Verification suite for CCWheel-5P (5 independent 12-zone color profiles + cold boot) in om-emu.

    python -u -I verify_ccwheel_5p.py <port> <token> --phase1
    python -u -I verify_ccwheel_5p.py <port> <token> --phase2
"""
import os
import re
import struct
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
OMS = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(OMS, 'stage0-tools'))
sys.path.insert(0, os.path.join(OMS, 'stage1-tools'))
import build_ccwheel_5p as B5P
import omdbg
import verify_a as V

# Override verify_a ORDER with our exact 44-mode carousel (adds 54..57, no 58/59)
V.ORDER = [7, 0, 1, 2, 5, 3, 6, 28, 21, 29, 30, 9, 31, 32] + list(range(11, 54)) + [61, 62, 54, 55, 56, 57, 63]

WRITER, READER, GETTER = 0x603e94bd, 0x603e94a4, 0x603e63fb
TARGETS = {
    'e14p': {
        'writer': 0x603e94bd, 'reader': 0x603e94a4, 'getter': 0x603e63fb,
        'app_pget': 0x6040c4c0, 'pget': 0x60063401, 'pset': 0x600634b2,
        'pfind': 0x60062554, 'pread': 0x60063aa1,
        'c3d_allow': 0x61048dc5, 'vd_pack': 0x60b129df, 'vd_cont': 0x60b12a3c,
        'vd_buf_off': 96, 'vd_s': 128,
        'hook_p': 0x60540c39, 'hook_lvz': 0x6045f8ab, 'lvz_cont': 0x6045f8b8,
        'end1': 0x60045f05, 'end1_min': 0x60349990, 'end1_max': 0x6034d000,
        'rect_m0': 0x612cb874, 'fill_alpha': 0x61046690,
        'probe_pcs': [0x60424ecc, 0x6042065d],
        'hooks': (
            (0x61048dc5, 'hookC3DAllow'), (0x60b129df, 'hookVDPack'), (0x60cc23fe, 'hookVDPack2'),
            (0x61046648, 'hookStrokePaint'), (0x60540c39, 'hookP'), (0x60ba9c4f, 'hookM'),
            (0x6006356f, 'hookS'), (0x60063401, 'hookG'), (0x611a4a6f, 'hookWDec'),
            (0x611a4ae6, 'hookWInc'), (0x6045f8ab, 'hookLVZones'), (0x611a91b2, 'hookReset'),
            (0x603f6932, 'hookRefresh'), (0x603e7f33, 'hookPostWrite'), (0x611aed43, 'hookCtor5028'),
        ),
    },
    'e143': {
        'writer': 0x603e8b4c, 'reader': 0x603e8b33, 'getter': 0x603e5bc8,
        'app_pget': 0x60410293, 'pget': 0x600627fa, 'pset': 0x600628ab,
        'pfind': 0x6006194d, 'pread': 0x60062e9a,
        'c3d_allow': 0x6103eab1, 'vd_pack': 0x60b075c5, 'vd_cont': 0x60b07626,
        'vd_buf_off': 188, 'vd_s': 252,
        'hook_p': 0x6056398e, 'hook_lvz': 0x604681b8, 'lvz_cont': 0x604681c5,
        'end1': 0x60045e3a, 'end1_min': 0x602f6800, 'end1_max': 0x6034d000,
        'rect_m0': 0x612b30e4, 'fill_alpha': 0x6103c596,
        'probe_pcs': [0x60429625, 0x604244c0],
        'hooks': (
            (0x6103eab1, 'hookC3DAllow'), (0x60b075c5, 'hookVDPack'), (0x60cb3a74, 'hookVDPack2'),
            (0x6103c54e, 'hookStrokePaint'), (0x6056398e, 'hookP'), (0x60b9ce94, 'hookM'),
            (0x60062968, 'hookS'), (0x600627fa, 'hookG'), (0x61195a51, 'hookWDec'),
            (0x61195ac8, 'hookWInc'), (0x604681b8, 'hookLVZones'), (0x6119a120, 'hookReset'),
            (0x603fa861, 'hookRefresh'), (0x603e7588, 'hookPostWrite'), (0x611a0348, 'hookCtor5028'),
        ),
    },
}

BUF = 0xa32e9800

PROFILES = {
    21: {'slot': 0, 'name': 'Color Creator',   'zones': [992, 993, 994, 995, 996, 997, 998, 999, 1000, 323, 324, 325], 'sharp': 969, 'contrast': 972, 'p902': 1, 'p967': 0},
    54: {'slot': 1, 'name': 'Color Profile 1', 'zones': list(range(921, 933)),                                         'sharp': 903, 'contrast': 906, 'p902': 2, 'p967': 0},
    55: {'slot': 2, 'name': 'Color Profile 2', 'zones': list(range(933, 945)),                                         'sharp': 904, 'contrast': 907, 'p902': 3, 'p967': 0},
    56: {'slot': 3, 'name': 'Color Profile 3', 'zones': list(range(945, 957)),                                         'sharp': 905, 'contrast': 908, 'p902': 1, 'p967': 1},
    57: {'slot': 4, 'name': 'Myset4',          'zones': [957, 958, 959, 960, 961, 962, 963, 964, 965, 326, 327, 328],  'sharp': 968, 'contrast': 971, 'p902': 2, 'p967': 1},
}

EXPECTED_PATTERNS = {
    21: {'sharp': 1,  'contrast': -1, 'zones': [1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -1]},
    54: {'sharp': 2,  'contrast': 0,  'zones': [2, 1, 0, -1, -2, 3, 0, 0, 0, 0, 0, 1]},
    55: {'sharp': -1, 'contrast': 2,  'zones': [-3, 0, 4, 0, 0, 0, 0, 0, 0, 0, 0, 2]},
    56: {'sharp': -2, 'contrast': 1,  'zones': [0, 0, 0, 5, -5, 0, 0, 0, 0, 0, 0, 0]},
    57: {'sharp': 1,  'contrast': 1,  'zones': [3, -2, 1, 0, -1, 2, 0, 0, 0, 0, -4, 4]},
}


def hitreg(x, k):
    v = (x.get('regs') or {}).get(k)
    return int(v, 16) if isinstance(v, str) else v


def s32(v):
    v &= 0xFFFFFFFF
    return v - (1 << 32) if v >= 0x80000000 else v


def s16(v):
    v &= 0xFFFF
    return v - 65536 if v > 32767 else v


def labels():
    lab = {}
    dis = os.path.join(HERE, 'build', 'ccwheel_5p.dis.txt')
    for m in re.finditer(r'^([0-9a-f]{8}) <([^>]+)>:\s*$', open(dis, encoding='utf-8').read(), re.M):
        lab.setdefault(m.group(2), int(m.group(1), 16))
    return lab


def u8_signed(b):
    return [x - 256 if x > 127 else x for x in b]


def load_live_layout(d, target):
    tcfg = TARGETS[target]
    syms, secs, base_cave, relocs = B5P.load_artifacts(target=target)
    hb = d.read(tcfg['hook_p'], 6)
    assert hb[0] == 0xdc, f'hookP @ 0x{tcfg["hook_p"]:08x} not patched: {hb.hex()}'
    live_cave_pack = (tcfg['hook_p'] + struct.unpack_from('<i', hb, 1)[0]) & 0xFFFFFFFF
    live_cave = (base_cave + (live_cave_pack - syms['cave_pack'])) & 0xFFFFFFFF
    if live_cave != base_cave:
        print(f'[reloc] detected live .text cave at 0x{live_cave:08x} (delta +0x{live_cave - base_cave:x})', flush=True)
    syms, secs = B5P.relocate_artifacts(syms, secs, base_cave, live_cave, relocs)
    return syms, secs


def detect_live_target(d):
    if d.read(TARGETS['e14p']['hook_p'], 1) == b'\xdc' and d.read(TARGETS['e14p']['c3d_allow'], 1) != b'\x04':
        return 'e14p'
    if d.read(TARGETS['e143']['hook_p'], 1) == b'\xdc':
        return 'e143'
    if d.read(TARGETS['e14p']['hook_p'], 1) == b'\xdc':
        return 'e14p'
    raise SystemExit('Cannot detect patched E14P or E143 target in live emulator!')


def main(argv):
    port, tok = int(argv[0]), argv[1]
    phase = argv[2] if len(argv) > 2 else '--phase1'
    target = argv[3] if len(argv) > 3 else 'auto'
    d = omdbg.Dbg(port, tok, 'e146')
    c = d.c
    fails = []

    def check(name, ok, detail=''):
        print('   %-76s %s%s' % (name, 'OK' if ok else 'FAIL', '' if ok else '  %s' % (detail,)), flush=True)
        if not ok:
            fails.append('%s: %s' % (name, detail))

    def wait():
        t0 = time.time()
        while time.time() - t0 < 240:
            try:
                if c.status().get('phase') == 'running':
                    return True
            except Exception:
                pass
            time.sleep(2)
        return False

    if not wait():
        print('not up')
        return 1
    d.detach()
    if target == 'auto':
        target = detect_live_target(d)
    tcfg = TARGETS[target]
    d.body = target if target == 'e143' else 'e146'
    if target == 'e143':
        V.ORDER = [7, 0, 1, 2, 5, 3, 6, 28, 21, 29, 30, 9, 31, 32, 11] + list(range(33, 42)) + [16] + list(range(42, 54)) + [61, 62, 54, 55, 56, 57, 63]
    print(f'[target] {target}', flush=True)
    L, secs = load_live_layout(d, target)
    GUARD, ARMED, N11, ZONES = L['cm_guard'], L['cm_armed'], L['cm_node11'], L['cm_zones']
    WRITER_ADDR, READER_ADDR = tcfg['writer'], tcfg['reader']
    APP_PGET_ADDR = tcfg['app_pget']
    PGET_ADDR, PFIND_ADDR, PREAD_ADDR = tcfg['pget'], tcfg['pfind'], tcfg['pread']
    C3D_ALLOW_ADDR, VD_PACK_ADDR, VD_CONT_ADDR = tcfg['c3d_allow'], tcfg['vd_pack'], tcfg['vd_cont']

    def w(sid, val):
        return d.call(WRITER_ADDR, d0=0, d1=2, a0=sid, a1=val, frame=(0xA0, 12))

    def r(sid):
        return s16(d.setting(sid))

    def pget(i, part=0, obj=0):
        res = d.call(PGET_ADDR, d0=i, d1=part, a0=obj, limit=100000, frame=(0xc0, 12))
        return s32(hitreg(res, 'd0'))

    def app_pget(i, part=0):
        res = d.call(APP_PGET_ADDR, d0=i, d1=part, a0=0, limit=100000, frame=(0, 4))
        return s32(hitreg(res, 'd0'))

    def pobj(i):
        res = d.call(PFIND_ADDR, d0=i, limit=50000, frame=(0x80, 20))
        a0 = hitreg(res, 'a0')
        return a0, (d.u32s(a0 + 4, 1)[0] if a0 else 0)

    def pread(i, part=0):
        res = d.call(PREAD_ADDR, d0=i, d1=part, a0=pobj(i)[1], limit=50000, frame=(0xc0, 12))
        return s32(hitreg(res, 'd0'))

    def flag(a):
        return struct.unpack('<I', d.read(a, 4))[0]

    def flags():
        return {'armed': flag(ARMED), 'node11': flag(N11), 'guard': flag(GUARD)}

    def vd_read():
        S = tcfg['vd_s']
        buf_off = tcfg['vd_buf_off']
        sp_top = hitreg(d.call(L['cc2_fill'], a0=BUF, frame=(0, 4), limit=200000), 'sp')
        res = d.dbg({'op': 'call', 'fn': hex(VD_PACK_ADDR), 'frame': [0, S], 'stops': [hex(VD_CONT_ADDR)],
                     'read': [[sp_top - S + buf_off, 13]], 'limit': 200000})
        rr = res.get('result', res)
        b = bytes.fromhex(rr['reads'][0]['hex']) if rr.get('reads') else b''
        req_z = u8_signed(d.read(BUF + 252, 12))
        return u8_signed(b[:12]), b[12] if len(b) == 13 else None, req_z

    if phase == '--phase1':
        print('=== PHASE 1: live verification + NVRAM setup ===', flush=True)
        for addr, sec in tcfg['hooks']:
            blob = secs[sec]
            got = d.read(addr, len(blob))
            check('%s at 0x%08x' % (sec, addr), got == blob)
        end1 = struct.unpack('<I', d.read(tcfg['end1'], 4))[0]
        check('section end word 1 in 0x%08x..0x%08x' % (tcfg['end1_min'], tcfg['end1_max']),
              tcfg['end1_min'] <= end1 <= tcfg['end1_max'], hex(end1))
        check('cc2_rect_m0_lcd (384x384 @ 368,112)', d.read(tcfg['rect_m0'], 8) == struct.pack('<4H', 384, 384, 368, 112))
        check('cc2_fill_alpha_020 (0.2f)', d.read(tcfg['fill_alpha'], 4) == struct.pack('<f', 0.2))

        allow_res = {k: hitreg(d.call(C3D_ALLOW_ADDR, d0=k, frame=(0, 0), limit=20000), 'd0') for k in (0, 1, 2, 3, 9)}
        check('C3D_ALLOW allows {0,1,2,9} rejects {3}',
              allow_res[0] == 1 and allow_res[1] == 1 and allow_res[2] == 1 and allow_res[9] == 1 and allow_res[3] == 0,
              allow_res)

        a = V.Inst(port, tok)
        a.d.body = d.body
        check('goto Picture Mode page', a.goto_pm(), a.state())

        print('--- Step 1: Dial all 5 profiles, check Sharpness/Contrast rows & 5028 wheel ---', flush=True)
        for m, info in PROFILES.items():
            if d.setting(111) != m:
                n = a.select(m)
            else:
                n = 0
            time.sleep(0.35)
            check('select(%d %s): d.setting(111)==%d, engine 38017==11, UI 38017==9' % (m, info['name'], m),
                  d.setting(111) == m and pget(38017, 0) == 11 and app_pget(38017, 0) == 9 and r(902) == info['p902'] and r(967) == info['p967'],
                  (d.setting(111), pget(38017, 0), app_pget(38017, 0), r(902), r(967)))

            # Test left-bar Sharpness (DOWN x1 -> main +1 gives +1) and Contrast (DOWN x2 -> main -1 gives -1)
            s_id, c_id = info['sharp'], info['contrast']
            w(s_id, 0); w(c_id, 0)
            c.key('down'); time.sleep(0.35)    # row 1: Sharpness (7)
            c.dial('main', 1); time.sleep(0.45)
            s_after_inc = r(s_id)
            s_eff = r(7)
            c.key('down'); time.sleep(0.35)    # row 2: Contrast (8)
            c.dial('main', -1); time.sleep(0.45)
            c_after_dec = r(c_id)
            c_eff = r(8)
            check('  %d left-bar rows live-update %d->7 (%d) and %d->8 (%d)' % (m, s_id, s_after_inc, c_id, c_after_dec),
                  s_after_inc == 1 and s_eff == 1 and c_after_dec == -1 and c_eff == -1,
                  (s_after_inc, s_eff, c_after_dec, c_eff))

            # Row 3: Wheel (5028)
            p_vd, p_api2 = tcfg['probe_pcs']
            d.probe(pcs=[p_vd, p_api2])
            d.hits(20000)
            c.key('down'); time.sleep(1.3)
            dhits = d.hits(20000).get('hits', [])
            d.detach()
            got_vd = any(hitreg(x, 'pc') == p_vd and hitreg(x, 'd0') == 5 for x in dhits) and any(hitreg(x, 'pc') == p_api2 and hitreg(x, 'd0') == 2 for x in dhits)
            rect_ok = True
            live_rect = None
            if target == 'e14p':
                live_rect = struct.unpack('<12H', d.read(0xa341ecc4, 24))
                rect_ok = (live_rect[4:8] == (384, 384, 368, 112))
            check('  %d DOWN x3 enters 1.5x C3D wheel and KEEPS 111=%d' % (m, m),
                  got_vd and rect_ok and d.setting(111) == m,
                  (got_vd, live_rect[4:8] if live_rect else None, d.setting(111)))

            # Quick dial test inside wheel on Profile 1 (54) and Myset4 (57)
            if m in (54, 57):
                w(615, 0); w(616, 0)
                c.dial('sub', 1); time.sleep(0.35)    # hue -> 11
                c.dial('main', 1); time.sleep(0.35)   # zone 11 -> +1 (or -1 depending on H3/616 dir)
                z11_val = r(info['zones'][11])
                z11_prop = pread(63210, 11)
                z11_cache = u8_signed(d.read(ZONES + 11, 1))[0]
                check('  %d wheel edit zone 11 updates storage=%d, 63210[11]=%d, cm_zones[11]=%d, keeps 111=%d' % (m, z11_val, z11_prop, z11_cache, m),
                      r(615) == 11 and z11_val != 0 and z11_val == z11_prop == z11_cache
                      and d.setting(111) == m and r(902) == info['p902'] and r(967) == info['p967'],
                      (r(615), z11_val, z11_prop, z11_cache, d.setting(111), r(902), r(967)))
            a.key('ok')
            a.goto_pm()

        print('--- Step 2: Populate 5 distinct 12-zone + Sharp/Contrast patterns & verify live isolation ---', flush=True)
        for m, pat in EXPECTED_PATTERNS.items():
            info = PROFILES[m]
            for i, z in enumerate(pat['zones']):
                w(info['zones'][i], z)
            w(info['sharp'], pat['sharp'])
            w(info['contrast'], pat['contrast'])

        # Cycle across all 5 profiles via UI dial and confirm live ISP properties/packets switch cleanly
        a.select(1); time.sleep(0.3)
        for m in (21, 54, 55, 56, 57):
            a.select(m); time.sleep(0.45)
            pat = EXPECTED_PATTERNS[m]
            info = PROFILES[m]
            p_z = [pread(63210, k) for k in range(12)]
            c_z = u8_signed(d.read(ZONES, 12))
            vd_z, _, req_z = vd_read()
            check('switch -> %d: 63210, cm_zones, vd_fill_13, cc2_fill & 7/8 match profile (tone 383/690/382=0)' % m,
                  p_z == pat['zones'] and c_z == pat['zones'] and vd_z == pat['zones'] and req_z == pat['zones']
                  and r(7) == pat['sharp'] and r(8) == pat['contrast'] and pget(38017, 0) == 11
                  and r(383) == 0 and r(690) == 0 and r(382) == 0,
                  (p_z[:4], c_z[:4], r(7), r(8), pget(38017, 0), r(383), r(690), r(382)))

        # Verify no cross-contamination across all 5 storage banks
        clean_all = True
        for m, pat in EXPECTED_PATTERNS.items():
            info = PROFILES[m]
            if [r(sid) for sid in info['zones']] != pat['zones'] or r(info['sharp']) != pat['sharp'] or r(info['contrast']) != pat['contrast']:
                clean_all = False
        check('all 5 storage banks hold independent values simultaneously', clean_all)

        print('--- Step 3: Long-press OK reset in Profile 2 (55) resets ONLY Profile 2 ---', flush=True)
        a.select(55); time.sleep(0.4)
        c.key('down'); time.sleep(0.3)
        c.key('down'); time.sleep(0.3)
        c.key('down'); time.sleep(1.2)
        c.dial('sub', 1); time.sleep(0.35)
        c.dial('main', 1); time.sleep(0.35)
        c.key('ok', hold=2.5); time.sleep(1.0)
        z55 = [r(sid) for sid in PROFILES[55]['zones']]
        other_ok = all(
            [r(sid) for sid in PROFILES[om]['zones']] == EXPECTED_PATTERNS[om]['zones']
            for om in (21, 54, 56, 57)
        )
        check('long-press OK in 55 resets ONLY 55 zones to 0 (keeps 55 S/C & other 4 profiles)',
              z55 == [0]*12 and [pread(63210, k) for k in range(12)] == [0]*12
              and r(904) == EXPECTED_PATTERNS[55]['sharp'] and r(907) == EXPECTED_PATTERNS[55]['contrast']
              and other_ok,
              (z55[:4], other_ok, r(904), r(907)))
        a.key('ok')

        # Re-populate Profile 2 (55), then switch to Profile 4 (57) and cycle Menu->OK to flush NVRAM cleanly
        for i, z in enumerate(EXPECTED_PATTERNS[55]['zones']):
            w(PROFILES[55]['zones'][i], z)
        a.goto_pm()
        a.select(57); time.sleep(0.5)
        c.key('menu'); time.sleep(0.8); c.key('menu'); time.sleep(0.8); c.key('ok'); time.sleep(1.0)
        check('settled in 57 before power-off flush', d.setting(111) == 57 and r(7) == 1 and r(8) == 1,
              (d.setting(111), r(7), r(8)))
        c.power(0)
        for _ in range(40):
            time.sleep(1.5)
            try:
                s = c.status()
            except Exception:
                break
            if s.get('phase') != 'running':
                print('   power-off saved NVRAM cleanly (phase=%s, error=%s)' % (s.get('phase'), s.get('error')), flush=True)
                break
        print('--- RESULT (--phase1): %s ---' % ('PASS' if not fails else 'FAIL (%d failed)' % len(fails)), flush=True)
        for f in fails:
            print('   -', f)
        return 1 if fails else 0

    else:
        print('=== PHASE 2: COLD BOOT FROM SAVED NVRAM ===', flush=True)
        # Check immediately on cold boot before moving ANY dial!
        p4_pat = EXPECTED_PATTERNS[57]
        p_z = [pread(63210, k) for k in range(12)]
        c_z = u8_signed(d.read(ZONES, 12))
        vd_z, _, req_z = vd_read()
        check('cold boot active mode == 57 (Myset4) via D111 reverse lookup', d.setting(111) == 57, d.setting(111))
        check('cold boot auto-promoted node 11 & hydrated cm_zones + 63210 + 7/8 without dialing',
              pget(38017, 0) == 11 and app_pget(38017, 0) == 9 and flags() == {'armed': 1, 'node11': 1, 'guard': 0}
              and pread(63153, 0) == 2 and p_z == p4_pat['zones'] and c_z == p4_pat['zones']
              and vd_z == p4_pat['zones'] and req_z == p4_pat['zones']
              and r(7) == p4_pat['sharp'] and r(8) == p4_pat['contrast']
              and r(383) == 0 and r(690) == 0 and r(382) == 0,
              (pget(38017, 0), flags(), pread(63153, 0), p_z[:4], c_z[:4], r(7), r(8)))
        d.write(BUF, 'aa' * 12)
        lv_boot = d.dbg({'op': 'call', 'fn': hex(tcfg['hook_lvz']), 'regs': {'a0': BUF, 'a2': 0x12345678},
                         'frame': [0, 0], 'stops': [hex(tcfg['lvz_cont'])], 'read': [[BUF, 12]], 'limit': 20000})
        lv_bytes = bytes.fromhex((lv_boot.get('result', lv_boot))['reads'][0]['hex'])
        check('cold boot LV 2948B packet receives Profile 4 12 zones without dialing',
              u8_signed(lv_bytes) == p4_pat['zones'], u8_signed(lv_bytes))

        all_persisted = True
        bad_bank = None
        for m, pat in EXPECTED_PATTERNS.items():
            info = PROFILES[m]
            gz = [r(sid) for sid in info['zones']]
            gs, gc = r(info['sharp']), r(info['contrast'])
            if gz != pat['zones'] or gs != pat['sharp'] or gc != pat['contrast']:
                all_persisted = False
                bad_bank = (m, gz[:4], gs, gc)
        check('ALL 5 profiles (zones + sharp + contrast) survived NVRAM cold boot', all_persisted, bad_bank)

        print('--- Mode ring & leaving to stock mode ---', flush=True)
        a = V.Inst(port, tok)
        a.d.body = d.body
        a.goto_pm()
        n1 = a.select(1)
        check('leaving 57 -> 1 (Natural) releases engine to stock node 2',
              n1 > 0 and d.setting(111) == 1 and pread(38017, 0) == 2 and flags() == {'armed': 0, 'node11': 0, 'guard': 0},
              (n1, d.setting(111), pread(38017, 0), flags()))

        for t in (21, 54, 55, 56, 57, 63, 9, 1):
            n = a.select(t)
            check('ring dial -> %d (%d detents)' % (t, n), n > 0 and d.setting(111) == t, (n, d.setting(111)))
            time.sleep(0.35)

    st = c.status()
    check('camera still running, no error', st.get('phase') == 'running' and not st.get('error'), st)
    print('--- RESULT (%s): %s ---' % (phase, 'PASS' if not fails else 'FAIL (%d failed)' % len(fails)), flush=True)
    for f in fails:
        print('   -', f)
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
