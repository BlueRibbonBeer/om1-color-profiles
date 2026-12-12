"""Verification suite for CCWheel-B (12-zone editor + C3D 12-zone wheel) in om-emu.

    python -u -I verify_ccwheel_b.py <port> <token>
"""
import os
import re
import struct
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
OMS = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(OMS, 'stage0-tools'))
sys.path.insert(0, os.path.join(OMS, 'stage1-tools'))
import omdbg
import verify_a as V

WRITER, READER, GETTER = 0x603e94bd, 0x603e94a4, 0x603e63fb
HANDLER = 0x60ba9c4f
ACC, CACHED = 0x60463765, 0x60463822
APP_PGET = 0x6040c4c0
HND, HND2 = 0xa32e8d30, 0xa32e8d58
PGET, PSET, PFIND, PREAD = 0x60063401, 0x600634b2, 0x60062554, 0x60063aa1
C3D_ALLOW = 0x61048dc5
C3D_IMG_LOOKUP = 0x61048161
VD_TYPE_TO_API = 0x60bb9610
VD_PACK = 0x60b129df
VD_CONT = 0x60b12a3c

BUF = 0xa32e9800
FAM = BUF + 0x300
PACK_NEXT, PACK_COPY = 0x60540c5a, 0x60540c3f
ZONE = [h * 12 // 30 for h in range(30)]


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
    dis = os.path.join(HERE, 'build', 'ccwheel_b.dis.txt')
    for m in re.finditer(r'^([0-9a-f]{8}) <([^>]+)>:\s*$', open(dis, encoding='utf-8').read(), re.M):
        lab.setdefault(m.group(2), int(m.group(1), 16))
    return lab


def main(argv):
    port, tok = int(argv[0]), argv[1]
    d = omdbg.Dbg(port, tok, 'e146')
    c = d.c
    L = labels()
    bdir = os.path.join(HERE, 'build')
    CAVE_PACK, CC2_FILL, CC2_SYNC = L['cave_pack'], L['cc2_fill'], L['cc2_sync']
    CAVE_MOD, CAVE_SET = L['cave_mod'], L['cave_set']
    GET_SPOOF = L['cave_get_spoof']
    SLOT2_TAB = L['slot2_id_tab']
    GUARD, ARMED, N11, ZONES = L['cm_guard'], L['cm_armed'], L['cm_node11'], L['cm_zones']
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
            time.sleep(4)
        return False

    if not wait():
        print('not up')
        return 1
    d.detach()

    def w(sid, val):
        return d.call(WRITER, d0=0, d1=2, a0=sid, a1=val, frame=(0xA0, 12))

    def r(sid):
        return s16(d.setting(sid))

    def pget(i, part=0, obj=0):
        res = d.call(PGET, d0=i, d1=part, a0=obj, limit=100000, frame=(0, 12))
        return s32(hitreg(res, 'd0'))

    def app_pget(i, part=0):
        res = d.call(APP_PGET, d0=i, d1=part, a0=0, limit=100000, frame=(0, 4))
        return s32(hitreg(res, 'd0'))

    def pobj(i):
        res = d.call(PFIND, d0=i, limit=50000, frame=(0, 20))
        a0 = hitreg(res, 'a0')
        return a0, (d.u32s(a0 + 4, 1)[0] if a0 else 0)

    def pcore(i, part, obj):
        res = d.call(PREAD, d0=i, d1=part, a0=obj, limit=50000, frame=(0, 12))
        return s32(hitreg(res, 'd0'))

    def pread(i, part=0):
        return pcore(i, part, pobj(i)[1])

    def pset(i, part, v):
        return d.call(PSET, d0=i, d1=part, a0=0, a1=v, limit=300000, frame=(0xF0, 40))

    def flag(a):
        return struct.unpack('<I', d.read(a, 4))[0]

    def setflag(a, v):
        return d.write(a, struct.pack('<I', v & 0xFFFFFFFF).hex())

    def sync(sid, val):
        return d.call(CC2_SYNC, d0=sid, d1=val, limit=600000, frame=(0, 4))

    def flags():
        return {'armed': flag(ARMED), 'node11': flag(N11), 'guard': flag(GUARD)}

    def drain():
        d.hits(20000)

    print('--- 1. patches & data live ---', flush=True)
    for addr, sec in ((0x61048dc5, 'hookC3DAllow'), (0x60b129df, 'hookVDPack'), (0x60cc23fe, 'hookVDPack2'),
                      (0x61046648, 'hookStrokePaint'), (0x60540c39, 'hookP'),
                      (0x60ba9c4f, 'hookM'), (0x6006356f, 'hookS'), (0x60063401, 'hookG'),
                      (0x611a4a6f, 'hookWDec'), (0x611a4ae6, 'hookWInc'), (0x6045f8ab, 'hookLVZones'),
                      (0x611a91b2, 'hookReset')):
        blob = open(os.path.join(bdir, sec + '.bin'), 'rb').read()
        got = d.read(addr, len(blob))
        check('%s at 0x%08x' % (sec, addr), got == blob, got.hex() if isinstance(got, bytes) else got)
    lv_acc = d.read(0x60463765, 6)
    check('0x60463765 LV accessor remains stock (no 11->9 spoof)',
          lv_acc == bytes.fromhex('fca0308d2ea3'), lv_acc.hex() if isinstance(lv_acc, bytes) else lv_acc)
    text = open(os.path.join(bdir, 'text.bin'), 'rb').read()
    cave_start = L['cave_vdpack']
    off = cave_start - 0x6030f05b
    code_len = GUARD - cave_start
    cave = d.read(cave_start, code_len)
    check('cave code 0x%08x (%d B)' % (cave_start, code_len), cave == text[off:off + code_len])
    check('section end word 1 = 0x60349990', struct.unpack('<I', d.read(0x60045f05, 4))[0] == 0x60349990)
    check('slot2_atlas_ptr', d.read(0x612cb204, 8) == struct.pack('<II', 0x612cb1e0, 1))
    check('slot2_id_ptr', d.read(0x612cb0fc, 8) == struct.pack('<II', SLOT2_TAB, 26))
    check('vd_switch_type0 -> api 5', struct.unpack('<I', d.read(0x60e65578, 4))[0] == 0x60bb962b)
    check('c3d_cc2_heap_21mb (0x612ca1d8 -> 0x610459ff)',
          struct.unpack('<I', d.read(0x612ca1d8, 4))[0] == 0x610459ff)
    check('isp_n11_no_bit19 (0x604a53b5 == cbcb)',
          d.read(0x604a53b5, 2) == bytes.fromhex('cbcb'))
    check('cc2_fill_alpha_020 (0x61046690 == 0.2f)',
          d.read(0x61046690, 4) == struct.pack('<f', 0.2))
    check('cc2_rect_m0_lcd (384x384 @ 368,112), m4/m5 (568x568 @ 946,248), and m6 (640x640 @ 908,280)',
          d.read(0x612cb874, 8) == struct.pack('<4H', 384, 384, 368, 112)
          and d.read(0x612cb8d4, 8) == struct.pack('<4H', 568, 568, 946, 248)
          and d.read(0x612cb8ec, 8) == struct.pack('<4H', 568, 568, 946, 248)
          and d.read(0x612cb904, 8) == struct.pack('<4H', 640, 640, 908, 280))
    sw_exp = b''.join(struct.pack('<II', k, v) for k, v in enumerate([2, 2, 3, 3, 4, 4, 5, 5, 6, 6, 7, 7]))
    check('12-zone top-right swatch tables patched (0x615026b0, 0x61519120, 0x61602898)',
          d.read(0x615026b0, len(sw_exp)) == sw_exp
          and d.read(0x61519120, len(sw_exp)) == sw_exp
          and d.read(0x61602898, len(sw_exp)) == sw_exp)
    # Note: reset flags to 0 in case a previous run already left state
    setflag(ARMED, 0); setflag(N11, 0); setflag(GUARD, 0)

    print('--- 2. C3D allow, slot 2 image lookup, and VARIOUS_DRAW type->api ---', flush=True)
    allow_res = {k: hitreg(d.call(C3D_ALLOW, d0=k, frame=(0, 0), limit=20000), 'd0') for k in (0, 1, 2, 3, 4, 8, 9, 10)}
    check('C3D_ALLOW allows {0,1,2,9} and rejects {3,4,8,10}',
          all(allow_res[k] == 1 for k in (0, 1, 2, 9)) and all(allow_res[k] == 0 for k in (3, 4, 8, 10)),
          allow_res)
    expected_rects = {
        350: 4,
        **{351 + i: 3 for i in range(12)},
        **{363 + i: 5 + (i * 18) // 12 for i in range(12)},
        375: 3,
    }
    bad_imgs = []
    for iid, exp_rect in expected_rects.items():
        d.write(BUF, 'aa' * 16)
        res = d.call(C3D_IMG_LOOKUP, d0=2, d1=iid, a0=BUF, frame=(0, 28), limit=50000)
        rc = hitreg(res, 'd0')
        val, rx, ry, rw, rh = struct.unpack('<I4H', d.read(BUF, 12))
        if rc != 0 or val != exp_rect or rw == 0 or rh == 0:
            bad_imgs.append((iid, rc, hex(val), (rx, ry, rw, rh)))
    check('C3D_IMG_LOOKUP(2, 350..375) all 26 succeed with atlas 0 rects', not bad_imgs, bad_imgs[:5])
    apis = {t: hitreg(d.call(VD_TYPE_TO_API, d0=t, frame=(0, 12), limit=20000), 'd0') for t in (0, 1, 3, 6)}
    check('VD_TYPE_TO_API: 0->5, 1->1, 3->2, 6->5', apis == {0: 5, 1: 1, 3: 2, 6: 5}, apis)

    print('--- 3. hookVDPack (VARIOUS_DRAW case 0 -> 12 zones + cursor) ---', flush=True)
    zones = [0, 1, 2, 3, 4, 5, -1, -2, -3, -4, -5, 7]
    for i, z in enumerate(zones):
        w(909 + i, z)
    w(615, 2)  # zone 2 -> cursor 3 (direct 0..11)
    sp_top = hitreg(d.call(CC2_FILL, a0=BUF, frame=(0, 4), limit=200000), 'sp')
    S = 128
    res = d.dbg({'op': 'call', 'fn': hex(VD_PACK), 'regs': {'d2': 0x11223344, 'd3': 0x55667788, 'a2': 0x12345678, 'a3': 0x87654321},
                 'frame': [0, S], 'stops': [hex(VD_CONT)], 'read': [[sp_top - S + 96, 13]], 'limit': 200000})
    r_res = res.get('result', res)
    vd_bytes = bytes.fromhex(r_res['reads'][0]['hex']) if r_res.get('reads') else b''
    vd_z = [x - 256 if x > 127 else x for x in vd_bytes[:12]]
    vd_cur = vd_bytes[12] if len(vd_bytes) == 13 else None
    stop_pc = int(r_res['stop']['runtime'], 16) if isinstance(r_res.get('stop'), dict) else None
    check('hookVDPack stops at vd_cont with sp/regs preserved and a0=sp+96',
          res.get('ok') and stop_pc == VD_CONT and hitreg(r_res, 'sp') == sp_top - S and hitreg(r_res, 'a0') == sp_top - S + 96
          and hitreg(r_res, 'd2') == 0x11223344 and hitreg(r_res, 'd3') == 0x55667788
          and hitreg(r_res, 'a2') == 0x12345678 and hitreg(r_res, 'a3') == 0x87654321,
          (stop_pc, hitreg(r_res, 'sp'), sp_top - S, hitreg(r_res, 'a0')))
    check('hookVDPack writes clamped zones + cursor 3 (hue 2)',
          vd_z == [0, 1, 2, 3, 4, 5, -1, -2, -3, -4, -5, 5] and vd_cur == 3, (vd_z, vd_cur))
    w(615, 15)  # legacy 12..29 fallback: 15 * 4 // 10 = 6 -> cursor 7
    res_leg = d.dbg({'op': 'call', 'fn': hex(VD_PACK), 'frame': [0, S], 'stops': [hex(VD_CONT)], 'read': [[sp_top - S + 96, 13]], 'limit': 200000})
    rl = res_leg.get('result', res_leg)
    leg_bytes = bytes.fromhex(rl['reads'][0]['hex']) if rl.get('reads') else b''
    check('hookVDPack legacy fallback: hue 15 -> zone 6 -> cursor 7',
          res_leg.get('ok') and len(leg_bytes) == 13 and leg_bytes[12] == 7,
          leg_bytes.hex())
    res_vd2 = d.dbg({'op': 'call', 'fn': hex(0x60cc23fe), 'regs': {'d2': 0x11223344, 'd3': 0x55667788, 'a2': 0x12345678, 'a3': 0x87654321},
                     'frame': [0, S], 'stops': [hex(0x60cc2851)], 'read': [[sp_top - S + 44, 13]], 'limit': 200000})
    r_vd2 = res_vd2.get('result', res_vd2)
    vd2_bytes = bytes.fromhex(r_vd2['reads'][0]['hex']) if r_vd2.get('reads') else b''
    vd2_z = [x - 256 if x > 127 else x for x in vd2_bytes[:12]]
    vd2_pc = int(r_vd2['stop']['runtime'], 16) if isinstance(r_vd2.get('stop'), dict) else None
    check('hookVDPack2 (0x60cc23fe) stops at 0x60cc2851 with a3=sp+44 and 12 zones + cursor 7',
          res_vd2.get('ok') and vd2_pc == 0x60cc2851 and hitreg(r_vd2, 'sp') == sp_top - S and hitreg(r_vd2, 'a3') == sp_top - S + 44
          and hitreg(r_vd2, 'd2') == 0x11223344 and hitreg(r_vd2, 'd3') == 0x55667788 and hitreg(r_vd2, 'a2') == 0x12345678
          and vd2_z == [0, 1, 2, 3, 4, 5, -1, -2, -3, -4, -5, 5] and vd2_bytes[12] == 7,
          (vd2_pc, vd2_bytes.hex()))
    res_sp = d.dbg({'op': 'call', 'fn': hex(0x61046648), 'regs': {'d0': 0x0badcafe, 'd3': 0},
                    'frame': [0, 64], 'stops': [hex(0x61046654)], 'read': [[sp_top - 64 + 4, 4]], 'limit': 50000})
    r_sp = res_sp.get('result', res_sp)
    sp_pc = int(r_sp['stop']['runtime'], 16) if isinstance(r_sp.get('stop'), dict) else None
    sp_alpha = struct.unpack('<I', bytes.fromhex(r_sp['reads'][0]['hex']))[0] if r_sp.get('reads') else None
    check('cave_stroke_paint sets gray (0.60f,0.60f,0.60f,0.85f) and preserves d0/d3/sp',
          res_sp.get('ok') and sp_pc == 0x61046654 and hitreg(r_sp, 'sp') == sp_top - 64
          and hitreg(r_sp, 'd0') == 0x0badcafe and hitreg(r_sp, 'd3') == 0
          and hitreg(r_sp, 'd1') == 0x3f19999a and hitreg(r_sp, 'a0') == 0x3f19999a
          and hitreg(r_sp, 'a1') == 0x3f19999a and sp_alpha == 0x3f59999a,
          (sp_pc, hex(hitreg(r_sp, 'd1') or 0), hex(sp_alpha or 0)))

    print('--- 4. cc2_sync, immediate arming, cold-boot-in-21, and hookG caller filter ---', flush=True)
    a = V.Inst(port, tok)
    if not a.goto_pm():
        check('picture mode page reached', False, a.state())
    n_enter = a.select(21) if d.setting(111) != 21 else 0
    check('dial reached 21 (111 == 21)', d.setting(111) == 21, (n_enter, d.setting(111)))
    # Test cave_set auto-promotion when armed=0, node11=0: pset(38017,0,9) promotes immediately!
    setflag(GUARD, 1); pset(38017, 0, 9); setflag(GUARD, 0)
    setflag(ARMED, 0); setflag(N11, 0)
    for i, z in enumerate(zones):
        w(909 + i, z)
    pset(38017, 0, 9)
    check('cave_set auto-promotes 38017=9 -> 11 even with armed=0, pushes 63153=1 & 63210[0..11]',
          flags() == {'armed': 1, 'node11': 1, 'guard': 0} and pread(38017, 0) == 11 and pread(63153, 0) == 1
          and [pread(63210, k) for k in range(12)] == [0, 1, 2, 3, 4, 5, -1, -2, -3, -4, -5, 5],
          (flags(), pread(38017, 0)))
    # Now reset raw node=9 (via guard=1, node11=0) to test sync(111,21) path cleanly
    setflag(N11, 0); setflag(ARMED, 0); setflag(GUARD, 1)
    pset(38017, 0, 9)
    setflag(GUARD, 0)
    for i, z in enumerate(zones):
        w(909 + i, z)
    w(615, 2); w(616, 0)
    sync(111, 21)
    check('sync(111, 21) arms immediately (no cm_seen gate) and holds node 11',
          flags() == {'armed': 1, 'node11': 1, 'guard': 0}, flags())
    check('  engine stored node is 11, 63153=1, 63210[0..11] pushed',
          pread(38017, 0) == 11 and pread(63153, 0) == 1 and [pread(63210, k) for k in range(12)] == [0, 1, 2, 3, 4, 5, -1, -2, -3, -4, -5, 5],
          (pread(38017, 0), pread(63153, 0)))
    check('  entering 21 synced 616 to cursor zone 2 (= 2)', r(616) == 2, r(616))
    check('  hookG spoofs 11 -> 9 only for UI (0x6040c4c0), engine pget sees real 11, 111 stays 21',
          app_pget(38017, 0) == 9 and pget(38017, 0) == 11 and pget(38017, 0, pobj(38017)[1]) == 11
          and d.setting(111) == 21 and d.get(111) == 21,
          (app_pget(38017, 0), pget(38017, 0), pget(38017, 0, pobj(38017)[1]), d.setting(111), d.get(111)))
    w(615, 1); w(616, 0)
    sync(616, -2)
    check('vivid dial (zone 1): 910 := -2, 911 keeps 2, 63210[1] := -2',
          r(910) == -2 and r(911) == 2 and pread(63210, 1) == -2, (r(910), r(911), pread(63210, 1)))
    snap_fwd = hitreg(sync(615, 12), 'd0')
    snap_bwd = hitreg(sync(615, 29), 'd0')
    check('sync(615, 12)->0 and sync(615, 29)->11 snap-wrap + sync 616 to zone 11 (920=5 -> 3)',
          snap_fwd == 0 and snap_bwd == 11 and r(616) == 3, (snap_fwd, snap_bwd, r(616)))
    sync(615, 2)
    check('zone 2 -> 616 := 2', r(616) == 2, r(616))
    # Reset raw node=9 via guard=1 to test sync(616, 3) cold-boot path + cave_get hydration!
    setflag(N11, 0); setflag(ARMED, 0); setflag(GUARD, 1)
    pset(38017, 0, 9)
    setflag(GUARD, 0)
    w(615, 1)
    sync(616, 3)
    check('cold-boot-in-21: sync(616, 3) arms, promotes node 11, writes 910 & 63210[1] := 3, keeps 111=21',
          flags() == {'armed': 1, 'node11': 1, 'guard': 0} and r(910) == 3 and pread(63210, 1) == 3
          and pread(38017, 0) == 11 and d.get(111) == 21,
          (flags(), r(910), pread(63210, 1), pread(38017, 0), d.get(111)))

    exp_z = bytes((x & 0xff) for x in [0, 3, 2, 3, 4, 5, -1, -2, -3, -4, -5, 5])
    check('cm_zones cache mirrors 12 clamped signed bytes',
          d.read(ZONES, 12) == exp_z, d.read(ZONES, 12).hex())

    # Test cave_get cold-boot auto-hydration (with stored 38017==11 and stored 38017==9, and a2/a3 preservation)
    setflag(ARMED, 0); setflag(N11, 0); d.write(ZONES, '00' * 12)
    g11 = d.call(APP_PGET, d0=38017, d1=0, a0=0, a2=0x11223344, a3=0x55667788, limit=200000, frame=(0, 4))
    check('cave_get cold-boot (38017==11, armed=0, node11=0) returns 9, hydrates cm_zones, sets armed=node11=1, keeps a2/a3',
          hitreg(g11, 'd0') == 9 and hitreg(g11, 'a2') == 0x11223344 and hitreg(g11, 'a3') == 0x55667788
          and flags() == {'armed': 1, 'node11': 1, 'guard': 0} and d.read(ZONES, 12) == exp_z,
          (g11.get('regs'), flags(), d.read(ZONES, 12).hex()))
    setflag(N11, 0); setflag(ARMED, 0); setflag(GUARD, 1); pset(38017, 0, 9); pset(63153, 0, 0); setflag(GUARD, 0)
    d.write(ZONES, '00' * 12)
    g9 = d.call(APP_PGET, d0=38017, d1=0, a0=0, a2=0x11223344, a3=0x55667788, limit=300000, frame=(0, 4))
    check('cave_get cold-boot (38017==9, armed=0, node11=0) returns 9, promotes 9->11, 63153=1, hydrates cm_zones, keeps a2/a3',
          hitreg(g9, 'd0') == 9 and hitreg(g9, 'a2') == 0x11223344 and hitreg(g9, 'a3') == 0x55667788
          and pread(38017, 0) == 11 and pread(63153, 0) == 1
          and flags() == {'armed': 1, 'node11': 1, 'guard': 0} and d.read(ZONES, 12) == exp_z,
          (g9.get('regs'), pread(38017, 0), pread(63153, 0), flags(), d.read(ZONES, 12).hex()))
    setflag(N11, 0)
    d.write(BUF, 'aa' * 12)
    lv0 = d.dbg({'op': 'call', 'fn': hex(0x6045f8ab), 'regs': {'a0': BUF, 'a2': 0x12345678},
                 'frame': [0, 0], 'stops': [hex(0x6045f8b8)], 'read': [[BUF, 12]], 'limit': 20000})
    lv0_r = lv0.get('result', lv0)
    lv0_pc = int(lv0_r['stop']['runtime'], 16) if isinstance(lv0_r.get('stop'), dict) else None
    lv0_b = bytes.fromhex(lv0_r['reads'][0]['hex']) if lv0_r.get('reads') else b''
    check('hookLVZones (cm_node11=0) zeroes BUF[0..11], preserves a2, stops at 0x6045f8b8',
          lv0.get('ok') and lv0_pc == 0x6045f8b8 and hitreg(lv0_r, 'a2') == 0x12345678 and lv0_b == b'\x00' * 12,
          (lv0_pc, hex(hitreg(lv0_r, 'a2') or 0), lv0_b.hex()))
    setflag(N11, 1)
    d.write(BUF, 'aa' * 12)
    lv1 = d.dbg({'op': 'call', 'fn': hex(0x6045f8ab), 'regs': {'a0': BUF, 'a2': 0x12345678},
                 'frame': [0, 0], 'stops': [hex(0x6045f8b8)], 'read': [[BUF, 12]], 'limit': 20000})
    lv1_r = lv1.get('result', lv1)
    lv1_pc = int(lv1_r['stop']['runtime'], 16) if isinstance(lv1_r.get('stop'), dict) else None
    lv1_b = bytes.fromhex(lv1_r['reads'][0]['hex']) if lv1_r.get('reads') else b''
    check('hookLVZones (cm_node11=1) copies cm_zones[0..11] -> BUF, preserves a2, stops at 0x6045f8b8',
          lv1.get('ok') and lv1_pc == 0x6045f8b8 and hitreg(lv1_r, 'a2') == 0x12345678 and lv1_b == exp_z,
          (lv1_pc, hex(hitreg(lv1_r, 'a2') or 0), lv1_b.hex()))

    print('--- 5. real UI dial walk + Menu + SCP + Color Creator ---', flush=True)
    for i in range(12):
        w(909 + i, 0)
    w(615, 0); w(616, 0)
    a.goto_pm()
    if d.setting(111) != 1:
        a.select(1)
    setflag(ARMED, 0); setflag(N11, 0); setflag(GUARD, 0)
    d.probe(pcs=[CAVE_MOD, CAVE_SET, GET_SPOOF], stack=[[GET_SPOOF, 4]])
    drain()
    n21 = a.select(21)
    time.sleep(0.5)
    h = d.hits(20000).get('hits', [])
    d.detach()
    ctx = next((hitreg(x, 'a0') for x in h if hitreg(x, 'pc') == CAVE_MOD), 0)
    spoof_callers = [x.get('stack', [None]*4)[3] for x in h if hitreg(x, 'pc') == GET_SPOOF]
    check('real UI select(21) reached 21 in %d detents and armed on first entry' % n21,
          n21 > 0 and flags()['armed'] == 1 and flags()['node11'] == 1 and pread(38017, 0) == 11,
          (n21, flags(), pread(38017, 0)))

    setflag(HND, pobj(38017)[1])
    setflag(HND2, pobj(17601)[1])
    acc_v = s32(hitreg(d.call(ACC, frame=(0, 0), limit=5000), 'd0'))
    d.write(BUF, 'aa' * 16)
    d.call(CACHED, a0=BUF, frame=(0x20, 8), limit=50000)
    pair = d.read(BUF, 2)
    check('LV accessor (0x60463765) + cached reader (0x60463822) hand out 11 while UI sees 9/21',
          acc_v == 11 and pair[0] == 11 and app_pget(38017, 0) == 9 and d.setting(111) == 21,
          (acc_v, pair.hex(), app_pget(38017, 0), d.setting(111)))
    setflag(HND, 0); setflag(HND2, 0)

    w(615, 0); w(616, 0); w(910, -1); w(911, 3)
    res1 = d.call(HANDLER, d0=615, d1=2, a0=ctx, a1=0, frame=(0xF0, 68), limit=4000000)
    res2 = d.call(HANDLER, d0=616, d1=-3, a0=ctx, a1=0, frame=(0xF0, 68), limit=4000000)
    check('real handler on 615=2, 616=-3 syncs 616, updates 911=-3 & 63210[2]=-3',
          res1.get('ok') and res2.get('ok') and r(615) == 2 and r(616) == -3 and r(911) == -3 and r(910) == -1 and pread(63210, 2) == -3,
          (r(615), r(616), r(911), r(910), pread(63210, 2)))

    c.key('menu'); time.sleep(1.0); c.settle(max_s=3)
    c.key('menu'); time.sleep(1.0); c.settle(max_s=3)
    c.key('ok'); time.sleep(1.0); c.settle(max_s=3)
    a.goto_pm()
    if d.setting(111) != 21:
        a.select(21)
    for i in range(12):
        w(909 + i, 0)
    w(615, 0); w(616, 0)
    d.probe(pcs=[0x60b11cc6, 0x60424ecc, 0x6042517a, 0x6042065d])
    drain()
    c.key('down')
    time.sleep(1.5)
    down_hits = d.hits(20000).get('hits', [])
    d.detach()
    got_vd_open = any(hitreg(x, 'pc') == 0x60424ecc and hitreg(x, 'd0') == 5 for x in down_hits)
    got_vd_draw = any(hitreg(x, 'pc') == 0x6042517a and hitreg(x, 'd0') == 5 for x in down_hits)
    got_vd_cc2 = any(hitreg(x, 'pc') == 0x6042065d and hitreg(x, 'd0') == 2 for x in down_hits)
    check('DOWN in 21 triggers vd_open(5) + vd_draw(5) + vd_cc2(2)',
          got_vd_open and got_vd_draw and got_vd_cc2,
          [(hex(hitreg(x, 'pc') or 0), hitreg(x, 'd0')) for x in down_hits[:10]])
    live_rect = struct.unpack('<12H', d.read(0xa341ecc4, 24))
    check('live C3D LCD rect (0xa341ecc4) uses 1.5x scale (384x384 @ 368,112)',
          live_rect[4:8] == (384, 384, 368, 112), live_rect[4:8])

    # Inside wheel: test 13 consecutive sub+1 ticks (no widget cur drift) + multi-zone main edit
    hues = []
    for _ in range(13):
        c.dial('sub', 1)
        time.sleep(0.35)
        hues.append(r(615))
    c.dial('sub', -1)
    time.sleep(0.4)
    hues.append(r(615))
    expected_hues = [11, 10, 9, 8, 7, 6, 5, 4, 3, 2, 1, 0, 11, 0]
    check('front dial 13x sub+1 + 1x sub-1 steps 1-to-1 with zero widget drift',
          hues == expected_hues, hues)
    c.dial('main', 1); time.sleep(0.4)
    c.dial('main', 1); time.sleep(0.4)
    c.dial('sub', 1); time.sleep(0.4)    # now zone 11 (cur synced to 0 -> 11)
    c.dial('main', -1); time.sleep(0.4)
    c.dial('main', -1); time.sleep(0.4)
    c.dial('sub', -1); time.sleep(0.4)   # back to zone 0 (w616 cur must sync back to +2 -> +3)
    c.dial('main', 1); time.sleep(0.4)
    check('multi-zone edit in wheel: zone 0=+3, zone 11=-2, engine sees 11, UI sees 9/21',
          r(909) == 3 and r(920) == -2 and pread(63210, 0) == 3 and pread(63210, 11) == -2
          and d.read(ZONES, 12) == bytes([3, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0xfe])
          and pget(38017, 0) == 11 and app_pget(38017, 0) == 9 and d.setting(111) == 21,
          (r(909), r(920), pread(63210, 0), pread(63210, 11), d.read(ZONES, 12).hex(), pget(38017, 0), app_pget(38017, 0), d.setting(111)))

    # Long-press OK inside wheel must reset ALL 12 zones (not just the active zone) to +/-0
    c.dial('sub', 1); time.sleep(0.35)     # zone 11
    c.dial('main', 1); time.sleep(0.35)    # zone 11 = -1
    c.dial('main', 1); time.sleep(0.35)    # zone 11 = 0 (or + -> check resets all 12!)
    c.key('ok', hold=2.5); time.sleep(1.0)
    res_rst = d.dbg({'op': 'call', 'fn': hex(VD_PACK), 'frame': [0, S], 'stops': [hex(VD_CONT)], 'read': [[sp_top - S + 96, 13]], 'limit': 200000})
    rl_rst = res_rst.get('result', res_rst)
    vd_rst = bytes.fromhex(rl_rst['reads'][0]['hex']) if rl_rst.get('reads') else b''
    check('long-press OK resets all 12 zones (909..920, 63210, cm_zones, 615, 616, vd_fill_13) to 0',
          all(r(909 + i) == 0 for i in range(12))
          and all(pread(63210, i) == 0 for i in range(12))
          and d.read(ZONES, 12) == b'\x00' * 12
          and r(615) == 0 and r(616) == 0
          and len(vd_rst) == 13 and vd_rst[:12] == b'\x00' * 12 and vd_rst[12] == 1,
          ([r(909 + i) for i in range(12)], [pread(63210, i) for i in range(12)], d.read(ZONES, 12).hex(), r(615), r(616), vd_rst.hex()))

    # Edge case: zone 11 non-zero while cursor returns to zone 0 (615=0, 616=0) -> long-press OK still resets zone 11
    c.dial('sub', 1); time.sleep(0.35)     # zone 11
    c.dial('main', 1); time.sleep(0.35)    # zone 11 = +1
    c.dial('main', 1); time.sleep(0.35)    # zone 11 = +2
    c.dial('sub', -1); time.sleep(0.35)    # back to zone 0 (615=0, 616=0, 920=+2)
    c.key('ok', hold=2.5); time.sleep(1.0)
    check('long-press OK with 615=0 & 616=0 still resets zone 11 (920=0, 63210[11]=0, cm_zones[11]=0)',
          r(920) == 0 and pread(63210, 11) == 0 and d.read(ZONES + 11, 1) == b'\x00'
          and r(615) == 0 and r(616) == 0,
          (r(920), pread(63210, 11), d.read(ZONES + 11, 1).hex(), r(615), r(616)))

    c.key('ok')
    time.sleep(1.0)
    st_down = c.status()
    check('camera stays running cleanly after DOWN wheel entry + OK exit',
          st_down.get('phase') == 'running' and not st_down.get('error'), st_down)
    a.goto_pm()
    n1 = a.select(1)
    check('leaving 21 -> 1 releases engine to stock node',
          n1 > 0 and flags()['armed'] == 0 and flags()['node11'] == 0 and pread(38017, 0) == 2,
          (n1, flags(), pread(38017, 0)))

    print('--- 6. regression: mode ring detent counts (1 -> 21 -> 63 -> 9 -> 1) ---', flush=True)
    exp = {21: 6, 63: 9, 9: 12, 1: 9}
    for t, n_exp in exp.items():
        n = a.select(t)
        check('dial -> %s in %s detents (base %d)' % (t, n, n_exp), n == n_exp, 'now %s' % d.setting(111))
        time.sleep(0.4)
    st = c.status()
    check('still running, no error', st.get('phase') == 'running' and not st.get('error'), st)
    print('   observed spoof hookG callers (38017):', spoof_callers[:8])

    print('--- RESULT: %s ---' % ('PASS' if not fails else 'FAIL (%d failed)' % len(fails)), flush=True)
    for f in fails:
        print('   -', f)
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
