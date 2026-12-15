#!/usr/bin/env python3
"""Live om-emu verification suite for OM-1 Crop Modes (E14P and E143).

Usage:
  python -u tests/verify_crop_modes.py <port> <token> --phase1 [--shots-dir DIR]
  python -u tests/verify_crop_modes.py <port> <token> --check-nvram <nvram.json>
  python -u tests/verify_crop_modes.py <port> <token> --phase2 [--shots-dir DIR]
  python -u tests/verify_crop_modes.py <port> <token> --evf [--shots-dir DIR]   (om-emu started with --device evf)
  python -u tests/verify_crop_modes.py <port> <token> --live-switch [--shots-dir DIR]
          (om-emu started on the rear LCD, no --device evf: the real sequence — boot, XPan, raise the
          camera to the eye (a live output switch), joystick; the AF target frame must appear on the EVF)
"""
import argparse
import base64
import io
import json
import os
import struct
import sys
import time
from PIL import Image
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(HERE, 'lib'))
import om
import omdbg

TARGET_CFG = {
    'e14p': {
        'body': 'e146',
        'ar_setv': 0x61080527,
        'ar_getv': 0x610805dd,
        'ic_get':  0x610e9069,
        'str_get': 0x610e90fe,
        'hook_ic': 0x610e9069,
        'get_zoom_area': 0x60c04392,
        'prebuilt': os.path.join(REPO, 'mods', 'crop-modes', 'prebuilt.json'),
        'tb_icons': (10942, 10938, 10940),   # 1:1 (5:4), 16:9 (XPan), 3:2 (21:9)
        'sc_icons': (5868, 5867, 5870),
    },
    'e143': {
        'body': 'e143',
        'ar_setv': 0x6106f097,
        'ar_getv': 0x6106f14d,
        'ic_get':  0x610dc004,
        'str_get': 0x610dc099,
        'hook_ic': 0x610dc004,
        'get_zoom_area': 0x60bf4d9f,
        'prebuilt': os.path.join(REPO, 'mods', 'crop-modes', 'prebuilt_e143.json'),
        'tb_icons': (10942, 10938, 10940),
        'sc_icons': (5868, 5867, 5870),
    },
}

CR_A1 = 0x62920986
CR_A2 = 0x62947124
CR_TG = 0x6295a6f0
CR_M44 = 0x62946da0


def detect_target_and_syms(d):
    """Detect e14p vs e143 and live relocated .text cave address from hook_ic jmp."""
    for tgt, cfg in TARGET_CFG.items():
        b = d.read(cfg['hook_ic'], 6)
        if isinstance(b, bytes) and len(b) == 6 and b[0] == 0xDC and b[5] == 0xCB:
            rel = struct.unpack_from('<i', b, 1)[0]
            live_cr_ic = (cfg['hook_ic'] + rel) & 0xFFFFFFFF
            doc = json.load(open(cfg['prebuilt'], encoding='utf-8'))
            base_cr_ic = int(doc['symbols']['cr_ic'], 16)
            delta = live_cr_ic - base_cr_ic
            if delta % 16 == 0:
                syms = {k: (int(v, 16) + delta) for k, v in doc['symbols'].items()}
                return tgt, cfg, syms
    raise SystemExit('ERROR: Could not detect live crop-modes hook_ic on target emulator')


def read_u8(d, addr):
    return d.read(addr, 1)[0]


def read_u32(d, addr):
    return struct.unpack('<I', d.read(addr, 4))[0]


def set_aspect(d, cfg, val):
    r = d.call(cfg['ar_setv'], d0=269, d1=val, frame=(0xa0, 20), limit=2000000)
    assert r.get('ok', True) is not False, r
    time.sleep(0.3)
    d.c.settle()


def get_aspect(d, cfg):
    r = d.call(cfg['ar_getv'], d0=269, frame=(0xa0, 24), limit=200000)
    v = r['regs']['d0']
    return v if isinstance(v, int) else int(v, 16)


def grab_img(c, save_path=None):
    png = c.frame()
    if save_path:
        os.makedirs(os.path.dirname(save_path), exist_ok=True)
        with open(save_path, 'wb') as f:
            f.write(png)
    return np.array(Image.open(io.BytesIO(png)).convert('RGB'))


def row_diff_count(a, b, y, x0=200, x1=700):
    return int(np.any(a[y, x0:x1] != b[y, x0:x1], axis=-1).sum())


def col_diff_count(a, b, x, y0=120, y1=480):
    return int(np.any(a[y0:y1, x] != b[y0:y1, x], axis=-1).sum())


def run_phase1(port, token, shots_dir):
    c = om.Client(port, token)
    st = c.wait_running(60)
    assert st is not None, 'om-emu never reached running phase'
    d = omdbg.Dbg(port, token)
    tgt, cfg, sy = detect_target_and_syms(d)
    d.body = cfg['body']
    print(f'[ok] Connected to {tgt.upper()} (cr_ic=0x{sy["cr_ic"]:08x}, cr_on=0x{sy["cr_on"]:08x})')
    c.settle()

    # 1. Start-up state checks
    cr_on = read_u8(d, sy['cr_on'])
    a1 = read_u8(d, CR_A1)
    a2 = read_u32(d, CR_A2)
    m44 = read_u32(d, CR_M44)
    print(f'[1] Boot state: cr_on={cr_on}, CR_A1={a1}, CR_A2={a2}, CR_M44(movie)={m44}')
    assert cr_on == 1, f'Expected cr_on=1 after boot, got {cr_on}'
    assert a1 == 1 and a2 == 1, f'Expected stock 4:3 (1), got A1={a1} A2={a2}'
    assert m44 == 0, f'Expected photo mode (CR_M44=0), got {m44}'

    # 2. String hook checks (0x7f68..0x7f6a + stock 292="4:3")
    for sid, want in ((0x7f68, '5:4'), (0x7f69, 'XPan'), (0x7f6a, '21:9'), (292, '4:3')):
        r = d.call(cfg['str_get'], d0=sid, frame=(0x80, 8), limit=100000)
        ptr = r['regs']['a0']
        ptr = ptr if isinstance(ptr, int) else int(ptr, 16)
        raw = d.read(ptr, 20)
        got = raw.decode('utf-16-le', errors='ignore').split('\0')[0]
        print(f'    str(0x{sid:x}) -> "{got}" (ptr=0x{ptr:08x})')
        assert got == want, f'str(0x{sid:x}): got {got!r}, want {want!r}'
    print('[2] PASS: cr_str serves 5:4 / XPan / 21:9 + stock strings cleanly')

    # 3. Icon hook checks (0x7fc4..0x7fcc)
    for k, (ew, eh) in enumerate([(100, 76)] * 3 + [(46, 34)] * 3 + [(160, 48)] * 3):
        r = d.call(cfg['ic_get'], d0=0x7fc4 + k, frame=(0, 0), limit=50000)
        ent = r['regs']['a0']
        ent = ent if isinstance(ent, int) else int(ent, 16)
        desc_ptr = read_u32(d, ent)
        fmt, w, h, bpp = struct.unpack('<4H', d.read(desc_ptr, 8))
        assert (fmt, w, h) == (14, ew, eh), (k, fmt, w, h, ew, eh)
    print('[3] PASS: cr_ic serves all 9 crop icon descriptors (strip/topbar/cell)')

    # 4. Live-view frame lines on Rear LCD (4:3 vs 16:9 vs 5:4 vs XPan vs 21:9)
    # Grab baseline 4:3 (1) and 16:9 (3)
    set_aspect(d, cfg, 1)
    img_43 = grab_img(c, os.path.join(shots_dir, f'{tgt}_01_43.png') if shots_dir else None)
    set_aspect(d, cfg, 3)
    img_169 = grab_img(c, os.path.join(shots_dir, f'{tgt}_02_169.png') if shots_dir else None)

    nfr0 = read_u32(d, sy['cr_nfr'])

    # Test XPan (6)
    set_aspect(d, cfg, 6)
    assert get_aspect(d, cfg) == 6 and read_u8(d, CR_A1) == 6 and read_u32(d, CR_A2) == 6
    img_xpan = grab_img(c, os.path.join(shots_dir, f'{tgt}_03_xpan.png') if shots_dir else None)
    nfr_xp = read_u32(d, sy['cr_nfr'])
    # Check top-bar & SCP-cell icon swap while in XPan (6): 10938 -> CR_IC0+4, 5867 -> CR_IC0+7
    for iid, idx in ((cfg['tb_icons'][1], 4), (cfg['sc_icons'][1], 7)):
        r = d.call(cfg['ic_get'], d0=iid, frame=(0, 0), limit=50000)
        ent = r['regs']['a0']
        ent = ent if isinstance(ent, int) else int(ent, 16)
        assert ent == sy['cr_ent'] + 4 * idx, f'XPan ic({iid}) got 0x{ent:08x}, expected cr_ent+{4*idx}'

    # Check frame line rows on XPan vs 4:3: y=134 and y=465 must differ heavily (>300 px), while y=47 (16:9 line) must NOT!
    d_xp_top = max(row_diff_count(img_xpan, img_43, y) for y in (133, 134, 135))
    d_xp_bot = max(row_diff_count(img_xpan, img_43, y) for y in (464, 465, 466))
    d_xp_169 = row_diff_count(img_xpan, img_43, 47)
    print(f'[4a] XPan (6): cr_nfr {nfr0}->{nfr_xp}, line diff y=134:{d_xp_top} y=465:{d_xp_bot} (16:9 y=47:{d_xp_169})')
    assert nfr_xp > nfr0, 'cr_nfr did not increment for XPan!'
    assert d_xp_top > 300 and d_xp_bot > 300, f'XPan frame lines not drawn! top={d_xp_top} bot={d_xp_bot}'
    assert d_xp_169 < 50, f'Stray 16:9 frame line at y=47 in XPan! diff={d_xp_169}'

    # Test 21:9 (7)
    set_aspect(d, cfg, 7)
    assert get_aspect(d, cfg) == 7
    img_219 = grab_img(c, os.path.join(shots_dir, f'{tgt}_04_219.png') if shots_dir else None)
    d_21_top = max(row_diff_count(img_219, img_43, y) for y in (106, 107, 108))
    d_21_bot = max(row_diff_count(img_219, img_43, y) for y in (491, 492, 493))
    print(f'[4b] 21:9 (7): line diff y=107:{d_21_top} y=492:{d_21_bot}')
    assert d_21_top > 300 and d_21_bot > 300, f'21:9 frame lines not drawn! top={d_21_top} bot={d_21_bot}'

    # Test 5:4 (5)
    set_aspect(d, cfg, 5)
    assert get_aspect(d, cfg) == 5
    img_54 = grab_img(c, os.path.join(shots_dir, f'{tgt}_05_54.png') if shots_dir else None)
    d_54_l = max(col_diff_count(img_54, img_169, x) for x in (74, 75, 76))
    d_54_r = max(col_diff_count(img_54, img_169, x) for x in (824, 825, 826))
    print(f'[4c] 5:4  (5): line diff x=75:{d_54_l} x=825:{d_54_r}')
    assert d_54_l > 250 and d_54_r > 250, f'5:4 frame lines not drawn! left={d_54_l} right={d_54_r}'
    print('[4] PASS: Live-view frame lines verified for XPan, 21:9, and 5:4!')

    # 5. Grid lines inside XPan strip (setting 155 = 1 = Rule of Thirds)
    set_aspect(d, cfg, 6)
    img_xp_nogrid = grab_img(c)
    d.call(cfg['ar_setv'], d0=155, d1=1, frame=(0xa0, 20), limit=2000000)
    time.sleep(0.3)
    c.settle()
    img_xp_grid = grab_img(c, os.path.join(shots_dir, f'{tgt}_06_xpan_grid.png') if shots_dir else None)
    # Thirds horizontal lines inside XPan (y=134..465, h=331): expected around y = 134+110=244 and y = 134+220=354!
    # And NO vertical grid line pixels above y=120 (outside the XPan strip)!
    in_strip_diff = int(np.any(img_xp_grid[150:450, 200:700] != img_xp_nogrid[150:450, 200:700], axis=-1).sum())
    above_strip_diff = int(np.any(img_xp_grid[60:120, 250:650] != img_xp_nogrid[60:120, 250:650], axis=-1).sum())
    print(f'[5] XPan Thirds grid: in-strip diff={in_strip_diff} px, above-strip (y=60..120) diff={above_strip_diff} px')
    assert in_strip_diff > 500, f'Grid lines not drawn in XPan strip! diff={in_strip_diff}'
    assert above_strip_diff == 0, f'Grid lines leaked outside XPan strip! above={above_strip_diff}'
    # Turn grid back off
    d.call(cfg['ar_setv'], d0=155, d1=0, frame=(0xa0, 20), limit=2000000)
    time.sleep(0.2)
    c.settle()
    print('[5] PASS: Strip-fitted grid lines stay strictly inside XPan crop!')

    # 6. Joystick input -> the stock AF target screen is built, which runs cr_spec.  The AF-spec
    # remap is gated on the eye-sensor state (CR_EYE == 2), so on the rear screen the spec keeps
    # the raw hidden-aspect id and cr_spn stays 0 here; --live-switch covers the EVF side.
    c.key('js_left')
    c.settle()
    grab_img(c, os.path.join(shots_dir, f'{tgt}_07_af_target_xpan.png') if shots_dir else None)
    spn = read_u32(d, sy['cr_spn'])
    assert spn == 0, f'cr_spn={spn} on the rear screen: the AF-spec remap must stay gated off there'
    print(f'[6] AF spec remap counter cr_spn={spn} (rear screen, eye away: 0 = gate closed)')
    c.key('ok')
    c.settle()

    # Open SCP overlay while in XPan (6) -> capture SCP shot
    c.key('ok')
    c.settle()
    grab_img(c, os.path.join(shots_dir, f'{tgt}_08_scp_xpan.png') if shots_dir else None)
    c.key('ok')
    c.settle()

    # 7. Power off while in XPan (6) -> triggers Save Guard!
    assert read_u8(d, CR_A1) == 6
    print('[7] Powering off (power=0) while in XPan (269=6) to verify Save Guard...')
    c.power(0)
    for _ in range(40):
        time.sleep(1.0)
        try:
            s = c.status()
        except Exception:
            break
        if s.get('phase') != 'running':
            print(f'    power-off completed cleanly (phase={s.get("phase")}, error={s.get("error")})')
            break
    print('[7] PASS: Phase 1 complete (power-off flushed NVRAM)')


def check_nvram(nvram_path):
    j = json.load(open(nvram_path, encoding='utf-8'))
    m = base64.b64decode(j['M'])
    a1 = m[0x286]
    a2 = struct.unpack_from('<I', m, 0x26a24)[0]
    tag = struct.unpack_from('<I', m, 0x39ff0)[0]
    # Store M 16-bit checksum: sum of all u16 words == 0 mod 65536
    words = struct.unpack_from(f'<{len(m)//2}H', m, 0)
    cks16 = sum(words) & 0xFFFF
    print(f'[nvram] M[0x286]={a1} (want 3), M[0x26a24]={a2} (want 3), M[0x39ff0]=0x{tag:08x} (want 0x43520006), cks16=0x{cks16:04x}')
    assert a1 == 3, f'Save Guard FAILED: M[0x286]={a1} (must be 3, never 6!)'
    assert a2 == 3, f'Save Guard FAILED: M[0x26a24]={a2} (must be 3, never 6!)'
    assert tag == 0x43520006, f'Save Guard FAILED: tag=0x{tag:08x} (want 0x43520006)'
    assert cks16 == 0, f'Save Guard FAILED: Store M checksum=0x{cks16:04x} != 0'
    print('[nvram] PASS: Save Guard sealed base 16:9 (3) + CR tag 0x43520006 + valid checksum!')


def run_phase2(port, token, shots_dir):
    c = om.Client(port, token)
    st = c.wait_running(60)
    assert st is not None, 'om-emu never reached running phase on cold boot'
    d = omdbg.Dbg(port, token)
    tgt, cfg, sy = detect_target_and_syms(d)
    d.body = cfg['body']
    c.settle()
    time.sleep(0.5)
    c.settle()

    cr_on = read_u8(d, sy['cr_on'])
    a1 = read_u8(d, CR_A1)
    a2 = read_u32(d, CR_A2)
    tg = read_u32(d, CR_TG)
    nfr = read_u32(d, sy['cr_nfr'])
    print(f'[phase2] Cold boot restored: cr_on={cr_on}, CR_A1={a1}, CR_A2={a2}, CR_TG=0x{tg:08x}, cr_nfr={nfr}')
    assert cr_on == 1, f'Expected cr_on=1 after cold boot, got {cr_on}'
    assert a1 == 6 and a2 == 6, f'Expected XPan (6) restored at boot, got A1={a1} A2={a2}'
    assert tg == 0, f'Expected CR_TG cleared after restore, got 0x{tg:08x}'
    assert nfr > 0, f'Expected XPan frame lines applied at boot, got cr_nfr={nfr}'
    img_boot = grab_img(c, os.path.join(shots_dir, f'{tgt}_08_coldboot_xpan.png') if shots_dir else None)
    # Switch to 4:3 to verify boot frame actually had XPan lines at y=134 and y=465
    set_aspect(d, cfg, 1)
    img_43 = grab_img(c)
    d_top = max(row_diff_count(img_boot, img_43, y) for y in (133, 134, 135))
    d_bot = max(row_diff_count(img_boot, img_43, y) for y in (464, 465, 466))
    print(f'[phase2] Cold-boot XPan frame line diff: y=134:{d_top}, y=465:{d_bot}')
    assert d_top > 300 and d_bot > 300, f'Cold-boot XPan frame lines missing! top={d_top} bot={d_bot}'
    print(f'[phase2] PASS ({tgt.upper()}): Cold-boot persistence + XPan frame lines verified!')


def read_u16(d, addr):
    return struct.unpack('<H', d.read(addr, 2))[0]


# Eye-sensor state byte the AF-spec remap is gated on (same address on E14P and E143): 2 = eye at the
# finder (the stock output selector picks the EVF), 1 = away (rear LCD).
CR_EYE = 0xa32c1f44


def eye(c, near):
    """A live LCD <-> EVF output switch, as the eye sensor makes it (not a boot-time --device choice)."""
    r = c.inp({'type': 'switch', 'id': 'eye', 'value': 1 if near else 0})
    c.settle()
    time.sleep(1.0)
    c.settle()
    return r


def green_px(im):
    r, g, b = (im[..., k].astype(int) for k in range(3))
    return int(((g > 180) & (r < 120) & (b < 120)).sum())


def run_live_switch(port, token, shots_dir):
    """The real-camera sequence: boot on the rear LCD, pick XPan, raise the camera to the eye (a live output
    switch), move the joystick, lower it again.  cr_spec runs when a joystick input builds the stock AF target
    screen, and its gate must be live at that moment: cr_spn may grow only while the eye is at the finder,
    and only then is the base-aspect AF target layout (a green AF frame) drawn."""
    c = om.Client(port, token)
    st = c.wait_running(60)
    assert st is not None, 'om-emu never reached running phase'
    d = omdbg.Dbg(port, token)
    tgt, cfg, sy = detect_target_and_syms(d)
    d.body = cfg['body']
    c.settle()
    print(f'[live] Connected to {tgt.upper()}')

    def phase():
        return c.status().get('phase'), c.status().get('error')

    # 0 = not yet sensed (a fresh boot leaves it so in om-emu), 1 = away; neither may open the gate
    assert read_u8(d, CR_EYE) in (0, 1), 'start on the rear LCD (eye away) for this test'
    set_aspect(d, cfg, 6)
    c.settle()
    assert get_aspect(d, cfg) == 6
    spn0 = read_u32(d, sy['cr_spn'])
    assert spn0 == 0, f'cr_spn={spn0} before any joystick input'
    c.key('js_right')
    c.settle()
    spn1 = read_u32(d, sy['cr_spn'])
    assert spn1 == spn0, f'rear screen: cr_spn grew {spn0} -> {spn1} with the eye away (gate open on the LCD!)'
    assert phase() == ('running', None), phase()
    print(f'[live] rear LCD + joystick: cr_spn={spn1} (remap gated off), phase running')

    eye(c, True)
    assert read_u8(d, CR_EYE) == 2, 'eye at the finder must read 2'
    c.key('js_right')
    c.settle()
    spn2 = read_u32(d, sy['cr_spn'])
    assert spn2 > spn1, f'EVF: cr_spn stayed {spn2} after a live switch (stale gate: no AF target frame)'
    im = grab_img(c, os.path.join(shots_dir, f'{tgt}_live_evf_af.png') if shots_dir else None)
    g = green_px(im)
    assert g > 300, f'EVF: no AF target frame drawn after the live switch (green px {g})'
    assert phase() == ('running', None), phase()
    print(f'[live] EVF + joystick: cr_spn {spn1} -> {spn2}, green AF frame px={g}, phase running')

    c.key('js_up')
    c.settle()
    spn3 = read_u32(d, sy['cr_spn'])
    assert spn3 > spn2 and phase() == ('running', None), (spn2, spn3, phase())
    im = grab_img(c, os.path.join(shots_dir, f'{tgt}_live_evf_af2.png') if shots_dir else None)
    assert green_px(im) > 300, 'EVF: AF target frame lost on the second joystick input'

    # the other two crop aspects on the EVF: 21:9 (7 -> 16:9) and 5:4 (5 -> 4:3)
    for asp in (7, 5):
        set_aspect(d, cfg, asp)
        c.settle()
        s0 = read_u32(d, sy['cr_spn'])
        c.key('js_right')
        c.settle()
        s1 = read_u32(d, sy['cr_spn'])
        assert s1 > s0, f'EVF aspect {asp}: cr_spn stayed {s1}'
        im = grab_img(c, os.path.join(shots_dir, f'{tgt}_live_evf_af_{asp}.png') if shots_dir else None)
        g = green_px(im)
        assert g > 300, f'EVF aspect {asp}: no AF target frame drawn (green px {g})'
        print(f'[live] EVF aspect {asp} + joystick: cr_spn {s0} -> {s1}, green AF frame px={g}')
    set_aspect(d, cfg, 6)
    c.settle()
    spn3 = read_u32(d, sy['cr_spn'])
    eye(c, False)
    assert read_u8(d, CR_EYE) == 1, 'eye away must read 1'
    c.key('js_right')
    c.settle()
    spn4 = read_u32(d, sy['cr_spn'])
    assert spn4 == spn3, f'back on the rear LCD: cr_spn grew {spn3} -> {spn4} (gate open on the LCD!)'
    assert phase() == ('running', None), phase()
    grab_img(c, os.path.join(shots_dir, f'{tgt}_live_lcd_after.png') if shots_dir else None)
    print(f'[live] back on the rear LCD + joystick: cr_spn={spn4} (gated off again), phase running')
    print(f'[live] PASS ({tgt.upper()}): live LCD -> EVF switch gates the AF-spec remap; AF target frame on the EVF')


def run_evf(port, token, shots_dir):
    """Verify OM-1 / OM-1 II native 1600x1200 EVF Style 1/2 frame lines and strip grid."""
    c = om.Client(port, token)
    st = c.wait_running(60)
    assert st is not None, 'om-emu never reached running phase'
    d = omdbg.Dbg(port, token)
    tgt, cfg, sy = detect_target_and_syms(d)
    d.body = cfg['body']
    c.settle()
    print(f'[evf] Connected to {tgt.upper()} EVF')

    set_aspect(d, cfg, 1)
    grab_img(c, os.path.join(shots_dir, f'{tgt}_evf_43.png') if shots_dir else None)

    nfr0 = read_u32(d, sy['cr_nfr'])
    set_aspect(d, cfg, 6)
    st_xp = read_u16(d, read_u32(d, sy['cr_fsp']))
    nfr1 = read_u32(d, sy['cr_nfr'])
    img_xp = grab_img(c, os.path.join(shots_dir, f'{tgt}_evf_xpan.png') if shots_dir else None)
    nonbg = np.any(img_xp[:1085, :] != img_xp[500, 100], axis=-1)
    ys = np.where(nonbg[:, 300:1300].sum(axis=1) > 700)[0].tolist()
    print(f'[evf] XPan (6): style={st_xp} (want 34), cr_nfr {nfr0}->{nfr1}, rows={ys}')
    assert st_xp == 34 and nfr1 > nfr0
    assert any(247 <= y <= 250 for y in ys) and any(837 <= y <= 840 for y in ys), ys

    set_aspect(d, cfg, 7)
    st_21 = read_u16(d, read_u32(d, sy['cr_fsp']))
    img_21 = grab_img(c, os.path.join(shots_dir, f'{tgt}_evf_219.png') if shots_dir else None)
    nonbg = np.any(img_21[:1085, :] != img_21[500, 100], axis=-1)
    ys = np.where(nonbg[:, 300:1300].sum(axis=1) > 700)[0].tolist()
    print(f'[evf] 21:9 (7): style={st_21} (want 35), rows={ys}')
    assert st_21 == 35
    assert any(200 <= y <= 203 for y in ys) and any(884 <= y <= 887 for y in ys), ys

    set_aspect(d, cfg, 5)
    st_54 = read_u16(d, read_u32(d, sy['cr_fsp']))
    img_54 = grab_img(c, os.path.join(shots_dir, f'{tgt}_evf_54.png') if shots_dir else None)
    nonbg = np.any(img_54[:1085, :] != img_54[500, 100], axis=-1)
    xs = np.where(nonbg[150:950, :].sum(axis=0) > 600)[0].tolist()
    print(f'[evf] 5:4  (5): style={st_54} (want 33), cols={xs}')
    assert st_54 == 33
    assert any(123 <= x <= 126 for x in xs) and any(1472 <= x <= 1475 for x in xs), xs

    set_aspect(d, cfg, 6)
    img0 = grab_img(c)
    d.call(cfg['ar_setv'], d0=155, d1=1, frame=(0xa0, 20), limit=2000000)
    time.sleep(0.3)
    c.settle()
    img1 = grab_img(c, os.path.join(shots_dir, f'{tgt}_evf_xpan_grid.png') if shots_dir else None)
    diff = np.any(img1 != img0, axis=-1)
    inside = int(diff[300:800, 300:1300].sum())
    above = int(diff[100:240, 300:1300].sum())
    print(f'[evf] XPan Thirds grid: inside={inside} px, above_y240={above} px')
    assert inside > 2000 and above == 0
    d.call(cfg['ar_setv'], d0=155, d1=0, frame=(0xa0, 20), limit=2000000)
    time.sleep(0.2)
    c.settle()
    print(f'[evf] PASS ({tgt.upper()}): 1600x1200 EVF Style 1/2 frame lines + strip grid verified!')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('port', type=int, nargs='?', default=8931)
    ap.add_argument('token', nargs='?', default='crop8931')
    ap.add_argument('--phase1', action='store_true')
    ap.add_argument('--check-nvram', metavar='PATH')
    ap.add_argument('--phase2', action='store_true')
    ap.add_argument('--evf', action='store_true')
    ap.add_argument('--live-switch', action='store_true')
    ap.add_argument('--shots-dir', default='')
    a = ap.parse_args()
    if a.phase1:
        run_phase1(a.port, a.token, a.shots_dir)
    if a.check_nvram:
        check_nvram(a.check_nvram)
    if a.phase2:
        run_phase2(a.port, a.token, a.shots_dir)
    if a.evf:
        run_evf(a.port, a.token, a.shots_dir)
    if a.live_switch:
        run_live_switch(a.port, a.token, a.shots_dir)
