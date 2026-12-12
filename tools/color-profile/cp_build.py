#!/usr/bin/env python3
"""Build the data edits that restore Color Profile 1-3 and Monochrome Profile 1-3 picture modes
(values 54-59) on the E146 build (OM-1 II v1.3 code; also the E146-on-E143 port image).

Port of caduceus-om5's firmware/om5ii/color_profiles.py (E148) to the E146 layout. v2: the first build
extended the value list, the records, the rule masks and six display tables and still drew the new tiles
blank, because the page takes names and icons from three more tables (group J) that it never touched; it
also reused the old tables' bytes while code still pointed into them. This build extends EVERY table keyed
by the picture-mode value list, repoints every reference into the old ones (base and interior) and raises
every loop the code bounds at 40. Addresses and the evidence for each are in e146_pmode_map.py; every one
is asserted against the image before anything is written, so a different build is refused, not patched.

    CP_GROUPS=A,B,C,D,E,F,G,H,I,J,K python cp_build.py <base_main.bin> <edits.json>

Groups (all on by default; a group off leaves its tables and code sites exactly as stock):
    A  value list, 64 B records (shared by settings 111/504/505), their descriptors
    B  rule masks: the 27 clauses that carry the 40-entry picture-mode mask
    G  group 111 also carries the two profile slot selectors (902, 967)
    C  label tables: LBL_TABLE, its EVF copy, and the super control panel's LBL3
    D  SCP carousel + the code that bounds it (next/prev, find-by-value, the sentinel row)
    E  PM carousel + its count
    F  the two Picture Mode page tables (still rows; the movie rows stay where they are)
    H  availability: the 53-row table the GUI asks, the 40-row one the raw editor asks
    I  actuator counts (Cursor_Move_Set_Mode_Actuator sizes its arrays from the same number)
    J  the direct Picture Mode page's own label and icon tables  <- what the tiles are drawn from
    K  the value -> icon table named by descriptors 504 and 497

Emits {runtime_addr_hex: hex_bytes}. cp_apply.py applies them to the descrambled main block; the
caller rescrambles and fixes the tail checksum (patch_fs1_e143.py's recipe, header untouched).
"""
import json
import os
import re
import struct
import sys

GROUPS = set(os.environ.get('CP_GROUPS', 'A,B,C,D,E,F,G,H,I,J,K').split(','))

sys.path.insert(0, '.')
import e146_pmode_map as M

B = M.BASE
img = open(sys.argv[1], 'rb').read()
assert len(img) == 0x1ffffc0, 'not a main code block'
out = sys.stdout.write

NV, NEW, NE, INS = M.N_MODES, M.NEW_VALUES, M.N_EXT, M.INS
NN = len(NEW)
LBL_ROWS = 67                        # stock rows of each label table
AV1, AV1_N = 0x605cebfc, 53           # the GUI's availability table
PM_CAR = 0x614fe7f0                  # the Picture Mode carousel
MASKS = (0x605aefdc, 0x605af07c, 0x605af11c, 0x605af1bc, 0x605af25c)
FOCUS_STACKING = 1356                # caduceus-om5's Focus Stacking setting id. E146's rule 15227 clauses
                                     # name 15209 instead, so this case does not fire on E146 (all 27 clauses
                                     # take the general mapping); see the handoff, section 7 P1
TEXT = dict(zip(M.CP, M.TEXT_CP))    # string ids of the real names
TEXT.update(zip(M.MONO, M.TEXT_MONO))


def R(a, n):
    return img[a - B:a - B + n]


def u32(a):
    return struct.unpack_from('<I', R(a, 4))[0]


def rows(addr, n, fmt):
    s = struct.calcsize(fmt)
    return [struct.unpack_from(fmt, R(addr, n * s), k * s) for k in range(n)]


def fail(msg):
    raise SystemExit('REFUSED: ' + msg)


def on(g):
    return g in GROUPS


def want(a, hexbytes):
    """The stock bytes at a code site, exactly."""
    got = R(a, len(bytes.fromhex(hexbytes))).hex()
    if got != hexbytes:
        fail('code site %s is %s, expected %s' % (hex(a), got, hexbytes))


def model_of(v):
    """The stock mode a new mode is modelled on (its record, availability, icon and artwork)."""
    return M.V_COLOR_CREATOR if v in M.CP else M.V_MONOCHROME


# ================================================================================ 1. verify the layout
r111, v111, nb, st = M.desc_record(img, 111)
r504, v504, _, _ = M.desc_record(img, 504)
r505, v505, _, _ = M.desc_record(img, 505)
if ((r111, v111), (r504, v504), (r505, v505)) != ((M.D111['rec'], M.D111['val']), (M.D504['rec'], M.D504['val']),
                                                 (M.D505['rec'], M.D505['val'])):
    fail('a picture-mode descriptor moved')
if not (nb == NV * 64 and st == 64):
    fail('descriptor 111 size/stride %d/%d' % (nb, st))
if not (R(r111, 2560) == R(r504, 2560) == R(r505, 2560)):
    fail('record tables are not identical copies')
if not (R(v111, 160) == R(v504, 160) == R(v505, 160)):
    fail('value arrays are not identical copies')
vals = list(struct.unpack('<%dI' % NV, R(v111, 4 * NV)))
if vals != M.VALUES:
    fail('value list differs: %s' % vals)
if vals[-1] != 63 or any(v in vals for v in NEW):
    fail('the sentinel 63 is not last, or 54..59 are already present')
recs = [R(r111 + 64 * i, 64) for i in range(NV)]
if struct.unpack('<4I', recs[vals.index(M.V_COLOR_CREATOR)][:16]) != (9, 0, 0, 0) \
        or struct.unpack('<4I', recs[vals.index(M.V_MONOCHROME)][:16]) != (5, 1, 0, 0):
    fail('the Color Creator / Monochrome records are not {9,0,0,0} / {5,1,0,0}')
if struct.unpack_from('<17H', R(M.GROUP_111, 34)) != M.GROUP_111_WORDS:
    fail('group 111 record differs')

# label tables: by-value lookups, count 67 in code
if R(M.LBL_TABLE, 8 * LBL_ROWS) != R(M.LBL2, 8 * LBL_ROWS):
    fail('the two label tables differ')
lbl = rows(M.LBL_TABLE, LBL_ROWS, '<II')
if [r[0] for r in lbl[:INS]] != vals[:INS] or lbl[INS] != (0x016a0001, 0xa75) or lbl[66] != (63, 0xd11):
    fail('label table 1 is not 39 base rows + 27 variant rows + the 63 row')
lbl3 = rows(M.LBL3, LBL_ROWS, '<II')
if [r[0] for r in lbl3[:NV]] != vals or lbl3[NV] != (0x0801, 11198):     # {type 1, art 8} -> Pop Art I
    fail('label table 3 is not 40 base rows + 27 variant rows')
if u32(0x6122009b) != M.LBL3:
    fail('label table 3 pointer site')
want(0x611c5ed8, 'fcdeb4c251618a43')
want(0x611c9f32, 'fcdea4ef51618a43')
want(0x61220097, '582cfcddf46557618543dd74')
want(0x612200dd, 'a000fcdef46557618a43ccb6')
want(0x61220186, 'fcdef46557618a43')

# page tables: 40 still rows; the movie rows of setting 0x60c follow and stay
PAGE = []
for desc_site, tbl in M.PM_PAGE:
    if R(desc_site, 4) != struct.pack('<HH', 111, NV) or u32(desc_site + 4) != tbl:
        fail('PM page descriptor %s is not {111,40,%s}' % (hex(desc_site), hex(tbl)))
    if struct.unpack('<HH', R(desc_site + 8, 4)) != (0x60c, 13) or u32(desc_site + 12) != tbl + 12 * NV:
        fail('the movie rows do not follow the still rows of %s' % hex(tbl))
    pr = rows(tbl, NV, '<3I')
    if [r[0] for r in pr] != vals:
        fail('PM page table %s values differ' % hex(tbl))
    PAGE.append((desc_site, tbl, pr))
want(0x614f0418, '6f00280030db4e610c060d00')
want(0x6154c174, '6f002800849c54610c060d00')

# the direct Picture Mode page's own tables (static: the tiles are drawn from them, by value)
if u32(M.PTBL_DESC) != 111 or u32(M.PTBL_DESC + 4) != M.PTBL_DESC_SHARED:
    fail('the page descriptor block does not start with setting 111')
PTBL = []
text_of = dict(lbl[:INS] + [lbl[66]])             # the base rows' label ids, the sentinel's included
for k, (tbl, kind) in enumerate(M.PTBL):
    if struct.unpack('<II', R(M.PTBL_DESC + 8 + 12 * k, 8)) != (tbl, NV):
        fail('page descriptor entry %d does not name %s with count 40' % (k, hex(tbl)))
    t = rows(tbl, NV, '<IHHI')
    if [r[0] for r in t] != vals or len({(r[1], r[3]) for r in t}) != 1:
        fail('page table %s is not 40 uniform rows in value order' % hex(tbl))
    if kind == 'label' and [r[2] for r in t] != [text_of[v] for v in vals]:
        fail('the page label table does not carry the label ids of the %d modes' % NV)
    PTBL.append((tbl, kind, t))
want(M.PTBL_DESC, '6f000000b4825161ec8251612800000000000000708651612800000000000000ec8951612800000007000000')

# carousels
car = rows(M.CAR_TABLE, NV, '<5I')
if [c[1] for c in car] != vals:
    fail('SCP carousel values differ from the value list')
pm = rows(PM_CAR, NV, '<5I')
if [r[0] for r in pm] != vals:
    fail('PM carousel values differ from the value list')
for psite in M.CAR_SCP_PTRS:
    if u32(psite) != M.CAR_TABLE:
        fail('SCP carousel reference at %s' % hex(psite))
for psite, off in M.CAR_SCP_PTRS_OFF:
    if u32(psite) != M.CAR_TABLE + off:
        fail('SCP carousel interior reference at %s (+%d)' % (hex(psite), off))
if u32(M.CAR_SCP_LAST) != M.CAR_TABLE + (NV - 1) * 20:
    fail('the SCP sentinel-row pointer does not name row 39')
want(0x611b7668, 'fcdc2c6c5061')
want(0x611b76ba, 'fcdc2c6c5061')
want(0x611b762b, 'fcdf386c5061')
want(0x611b7d55, 'fcdf346f5061')
for csite, op in zip(M.CAR_SCP_COUNTS, (0xaa, 0xaa, 0xa0, 0xa0)):
    if R(csite, 2) != bytes([op, 40]):
        fail('SCP count site %s is not `cmp 40`' % hex(csite))
if R(M.CAR_SCP_LAST_INDEX, 2) != bytes([0x8a, NV - 1]):
    fail('the SCP last-index site is not `mov 39,d2`')
for psite in M.CAR_PM_PTRS:
    if u32(psite) != PM_CAR:
        fail('PM carousel reference at %s' % hex(psite))
for psite, off in M.CAR_PM_PTRS_OFF:
    if u32(psite) != PM_CAR + off:
        fail('PM carousel interior reference at %s (+%d)' % (hex(psite), off))
if R(M.CAR_PM_COUNT, 2) != bytes([0x8a, 40]):
    fail('PM carousel count site is not `mov 40,d2`')

# availability and icons
av1 = rows(AV1, AV1_N, '<II')
av_of = dict(av1)
if len(av_of) != AV1_N:
    fail('duplicate rows in the availability table')
if any(v not in av_of for v in vals):
    fail('the availability table does not cover the stock modes')
if any(v in av_of for v in NEW):
    fail('availability rows for 54..59 already exist')
if [r[0] for r in rows(M.AVAIL2, NV, '<II')] != vals:
    fail('availability table 2 values differ')
if [r[0] for r in rows(M.ICON_TABLE, NV, '<II')] != vals:
    fail('icon table values differ')
for psite, csite in M.ICON_DESC:
    if u32(psite) != M.ICON_TABLE or u32(csite) != NV:
        fail('icon descriptor at %s' % hex(psite))
want(0x61601bb4, '285d37600d000000f8010000')
want(0x61601c64, 'f90100008815606128000000')
want(0x603f3d14, 'fcd0fceb5c60')
want(0x603f3d27, 'af35')
want(0x612b6ce3, 'fcdde80f60618028')
if R(M.AVAIL2_COUNT, 2) != bytes([0x80, NV]):
    fail('availability table 2 count site is not `mov 40,d0`')
if u32(0x603f3d16) != AV1 or u32(M.AVAIL2_PTR) != M.AVAIL2:
    fail('an availability pointer site')
for site in (0x611a3bab, 0x611a3bbf, 0x611a3e54, 0x611a64cd):
    if R(site, 1) != b'\x28':
        fail('actuator count site %s is not 40' % hex(site))
AVAIL = {v: av_of[model_of(v)] for v in NEW}      # available exactly when Color Creator / Monochrome is
out('layout verified: %d stock modes with the sentinel 63 last; label tables x3, page tables x2, page tables x3,\n'
    'carousels x2, availability x2, icon table x1; every code site holds its stock bytes\n' % NV)

# rule clauses carrying the picture-mode mask: every 16 B clause in the image whose mask is one of the
# five 40-pair masks, found through the masks' references, so the clauses beyond RULE_REC's 21 are included
clauses = {}
for mp in MASKS:
    if [p[0] for p in rows(mp, NV, '<HH')] != vals:
        fail('rule mask %s is not the 40 values in order' % hex(mp))
    needle, j = struct.pack('<I', mp), 0
    while True:
        j = img.find(needle, j)
        if j < 0:
            break
        ca = j + B - 8
        cp, cn, rid, mp2, mn, z = struct.unpack('<IHHIHH', R(ca, 16))
        if mp2 == mp and mn == NV and 0 < cn <= 32 and 0x60221020 <= cp < 0x62020fe0:
            if ca in clauses:
                fail('clause %s counted twice' % hex(ca))
            clauses[ca] = (cp, cn, mp)
        j += 1
if len(clauses) != 27:
    fail('found %d rule clauses with the picture-mode mask, expected 27' % len(clauses))
out('rule clauses carrying the picture-mode mask: %d (21 under RULE_REC, 6 further on)\n' % len(clauses))


def extend_mask(pairs, fs):
    """46 pairs in the new value order. A pair is {value, mapped value}: the mode a picture mode is treated as
    while the clause's condition holds (the stock masks keep the basic modes and send Color Creator and every
    ART filter to Natural (1), or everything to Natural). As in caduceus-om5's recipe, a new mode maps to
    ITSELF where the stock mode it is modelled on maps to itself (Color Creator for the Color Profiles,
    Monochrome for the Monochrome Profiles) and otherwise follows that mode; under Focus Stacking both go to
    Natural, as E147's rule has it. (v1 keyed the stock pairs by list index instead of value and so mapped the
    Color Profiles to Muted and the Monochrome Profiles to Portrait.)"""
    d = dict(pairs)
    o = list(pairs[:INS])
    for v in NEW:
        ref = model_of(v)
        o.append((v, 1 if fs else (v if d[ref] == ref else d[ref])))
    return o + list(pairs[INS:])


# ================================================================================ 2. the freed regions
# The old tables become garbage once written over, so a region is only freed when every word in the image
# that points into it is one this build repoints (checked in section 5). Exact extents, nothing beyond.
FREED = []                       # mutable [lo, hi, group, what]; lo advances as blocks are placed
if on('A'):
    FREED += [[M.D504['rec'], M.D505['rec'] + 2560, 'A', 'the 504/505 record copies'],
              [M.D504['val'], M.D505['val'] + 160, 'A', 'the 504/505 value copies'],
              [M.D111['rec'], M.D111['rec'] + 2560, 'A', "111's own old record table"]]
if on('B'):
    FREED += [[0x605aefdc, 0x605aefdc + 160, 'B', 'old rule mask 1'],
              [0x605af07c, 0x605af2fc, 'B', 'old rule masks 2-5']]
if on('C'):
    FREED += [[M.LBL_TABLE, M.LBL_TABLE + 8 * LBL_ROWS, 'C', 'old label table 1'],
              [M.LBL2, M.LBL2 + 8 * LBL_ROWS, 'C', 'old label table 2'],
              [M.LBL3, M.LBL3 + 8 * LBL_ROWS, 'C', 'old label table 3']]
if on('D'):
    FREED.append([M.CAR_TABLE, M.CAR_TABLE + 20 * NV, 'D', 'old SCP carousel'])
if on('E'):
    FREED.append([PM_CAR, PM_CAR + 20 * NV, 'E', 'old PM carousel'])
if on('F'):
    FREED += [[tbl, tbl + 12 * NV, 'F', 'old PM page table'] for _, tbl in M.PM_PAGE]
if on('H'):
    FREED += [[AV1, AV1 + 8 * AV1_N, 'H', 'old availability table'],
              [M.AVAIL2, M.AVAIL2 + 8 * NV, 'H', 'old availability table 2']]
if on('J'):
    FREED += [[tbl, tbl + 12 * NV, 'J', 'old page table (%s)' % kind] for tbl, kind in M.PTBL]
if on('K'):
    FREED.append([M.ICON_TABLE, M.ICON_TABLE + 8 * NV, 'K', 'old icon table'])
FREED0 = [(lo, hi, g, what) for lo, hi, g, what in FREED]
for lo, hi, g, what in FREED:
    if hi <= lo or (hi - lo) % 4 or hi > B + len(img):
        fail('bad freed region %s..%s' % (hex(lo), hex(hi)))

edits = {}
used = {}


def put(data, what):
    """Best fit into the smallest freed region that still holds it, so the big blobs keep the big regions."""
    best = None
    for r in FREED:
        a = (r[0] + 3) & ~3
        if a + len(data) <= r[1]:
            slack = r[1] - a - len(data)
            if best is None or slack < best[0]:
                best = (slack, r, a)
    if best is None:
        fail('no space for %s (%d bytes)' % (what, len(data)))
    _, r, a = best
    edits[hex(a)] = data.hex()
    used[hex(a)] = '%s, %d B' % (what, len(data))
    r[0] = a + len(data)
    return a


def set_u32(a, v, what):
    edits[hex(a)] = struct.pack('<I', v).hex()


# ================================================================================ 3. the new tables
if on('A'):
    # Record word k is the raw value written into group 111's setting 1+k (word 0 -> setting 111, the raw picture
    # mode); the displayed value comes from a reverse lookup of 111's raw value through the records' word 0, so
    # two modes must not share a record: a new record that copied Color Creator's {9,0,0,0} made selecting Color
    # Profile 1-3 store picture mode 21 (measured on the emulator). {value, 0, 0, 0} stores 54..59, which keeps
    # the tiles and the selection right, but 54..59 are NOT raw modes the E146 engine knows: the image does not
    # change (see COLORWHEEL_PORT_E146_PLAN.md for the engine-side encoding still to be done).
    new_recs = recs[:INS] + [struct.pack('<4I', v, 0, 0, 0) + bytes(48) for v in NEW] + recs[INS:]
    rec_addr = put(b''.join(new_recs), 'records, 46 x 64 B')
    val_addr = put(struct.pack('<%dI' % NE, *(vals[:INS] + NEW + vals[INS:])), 'value list, 46')
    for sid in (111, 504, 505):
        for i in range(M.DESC_N):
            if struct.unpack_from('<H', img, M.DESC_DB - B + 20 * i)[0] == sid:
                edits[hex(M.DESC_DB + 20 * i + 4)] = struct.pack('<IIH', rec_addr, val_addr, NE * 64).hex()
                break
        else:
            fail('descriptor %d not found' % sid)
    out('A  records @%s, values @%s: 46 entries, sentinel last; the new records are {value, 0, 0, 0}\n'
        % (hex(rec_addr), hex(val_addr)))

if on('B'):
    masks = {}
    for ca, (cp, cn, mp) in sorted(clauses.items()):
        conds = [struct.unpack_from('<HH', R(cp + 4 * t, 4)) for t in range(cn)]
        blob = b''.join(struct.pack('<HH', *p) for p in extend_mask(rows(mp, NV, '<HH'), FOCUS_STACKING in [c[0] for c in conds if c[1] == 1]))
        if blob not in masks:
            masks[blob] = put(blob, 'rule mask, 46 pairs')
        edits[hex(ca + 8)] = struct.pack('<IH', masks[blob], NE).hex()
    out('B  %d clauses -> %d extended masks\n' % (len(clauses), len(masks)))

if on('G'):
    edits[hex(M.GROUP_111)] = struct.pack('<7H', 111, 111, 1710, 361, M.CC2_SELECT, M.MONO_SELECT, 3200).hex()
    out('G  group 111 carries 902 and 967\n')

if on('C'):
    # by-value tables: the six rows go after the stock 67, so no existing row moves
    lbl_blob = b''.join(struct.pack('<II', *r) for r in lbl) + b''.join(struct.pack('<II', v, TEXT[v]) for v in NEW)
    lbl_addr = put(lbl_blob, 'label tables 1+2, 73 rows')       # identical in stock: one copy serves both
    art_of = dict(lbl3[:NV])
    lbl3_blob = b''.join(struct.pack('<II', *r) for r in lbl3) + \
        b''.join(struct.pack('<II', v, art_of[model_of(v)]) for v in NEW)
    lbl3_addr = put(lbl3_blob, 'label table 3, 73 rows')
    for psite, csite in M.LBL_SITES:
        set_u32(psite, lbl3_addr if psite in (0x6122009b, 0x612200e1, 0x61220188) else lbl_addr, 'label table')
        edits[hex(csite)] = bytes([LBL_ROWS + NN]).hex()
    out('C  label tables -> %s (2 sites) and %s (3 sites), count 67 -> 73, names: Color/Monochrome Profile 1-3\n'
        % (hex(lbl_addr), hex(lbl3_addr)))

if on('D'):
    scp = car[:INS] + [(0, v, 0, 0, AVAIL[v]) for v in NEW] + car[INS:]
    scp_addr = put(b''.join(struct.pack('<5I', *c) for c in scp), 'SCP carousel, 46 x 20 B')
    for psite in M.CAR_SCP_PTRS:
        set_u32(psite, scp_addr, 'SCP carousel')
    for psite, off in M.CAR_SCP_PTRS_OFF:
        set_u32(psite, scp_addr + off, 'SCP carousel interior')
    set_u32(M.CAR_SCP_LAST, scp_addr + (NE - 1) * 20, 'SCP sentinel row')
    edits[hex(M.CAR_SCP_LAST_INDEX + 1)] = bytes([NE - 1]).hex()
    for csite in M.CAR_SCP_COUNTS:
        edits[hex(csite + 1)] = bytes([NE]).hex()
    out('D  SCP carousel -> %s: 5 base + 3 interior references, the sentinel row pointer, 4 bounds 40 -> 46, last index 39 -> 45\n'
        % hex(scp_addr))

if on('E'):
    pm_new = pm[:INS] + [(v, AVAIL[v], v, 0, 0) for v in NEW] + pm[INS:]
    pm_addr = put(b''.join(struct.pack('<5I', *r) for r in pm_new), 'PM carousel, 46 x 20 B')
    for psite in M.CAR_PM_PTRS:
        set_u32(psite, pm_addr, 'PM carousel')
    for psite, off in M.CAR_PM_PTRS_OFF:
        set_u32(psite, pm_addr + off, 'PM carousel interior')
    edits[hex(M.CAR_PM_COUNT + 1)] = bytes([NE]).hex()
    out('E  PM carousel -> %s: 4 base + 1 interior references, count 40 -> 46\n' % hex(pm_addr))

if on('F'):
    for desc_site, tbl, pr in PAGE:
        icon_of = {r[0]: r[1] for r in pr}
        new_page = pr[:INS] + [(v, icon_of[model_of(v)], pr[0][2]) for v in NEW] + pr[INS:]
        page_addr = put(b''.join(struct.pack('<3I', *r) for r in new_page), 'PM page table, 46 x 12 B')
        edits[hex(desc_site + 2)] = struct.pack('<H', NE).hex()
        set_u32(desc_site + 4, page_addr, 'PM page table')
    out('F  PM page tables: 46 still rows each (the movie rows of setting 0x60c stay), count 40 -> 46\n')

if on('H'):
    av_new = av1 + [(v, AVAIL[v]) for v in NEW]
    av_addr = put(b''.join(struct.pack('<II', *r) for r in av_new), 'availability table, 59 x 8 B')
    set_u32(0x603f3d16, av_addr, 'availability table')
    edits[hex(0x603f3d28)] = bytes([len(av_new)]).hex()
    av2_new = rows(M.AVAIL2, NV, '<II')
    av2_new = av2_new[:INS] + [(v, AVAIL[v]) for v in NEW] + av2_new[INS:]
    av2_addr = put(b''.join(struct.pack('<II', *r) for r in av2_new), 'availability table 2, 46 x 8 B')
    set_u32(M.AVAIL2_PTR, av2_addr, 'availability table 2')
    edits[hex(M.AVAIL2_COUNT + 1)] = bytes([NE]).hex()
    out('H  availability: 53 -> %d rows @%s, and 40 -> 46 rows @%s\n' % (len(av_new), hex(av_addr), hex(av2_addr)))

if on('I'):
    for site in (0x611a3bab, 0x611a3bbf, 0x611a3e54, 0x611a64cd):
        edits[hex(site)] = bytes([NE]).hex()
    out('I  actuator: 4 count sites 40 -> 46\n')

if on('J'):
    for k, (tbl, kind, t) in enumerate(PTBL):
        src = {r[0]: r for r in t}
        # the label table's new rows carry the real names; the two icon tables borrow Color Creator's / Monochrome's
        new_t = t[:INS] + [(v, t[0][1], TEXT[v] if kind == 'label' else src[model_of(v)][2], t[0][3]) for v in NEW] + t[INS:]
        addr = put(b''.join(struct.pack('<IHHI', *r) for r in new_t), 'page table (%s), 46 x 12 B' % kind)
        set_u32(M.PTBL_DESC + 8 + 12 * k, addr, 'page table (%s)' % kind)
        edits[hex(M.PTBL_DESC + 12 + 12 * k)] = struct.pack('<I', NE).hex()
    out('J  the page\'s own label and icon tables: 46 rows each, counts 40 -> 46 (this is what the tiles are drawn from)\n')

if on('K'):
    icon_of = {r[0]: r[1] for r in rows(M.ICON_TABLE, NV, '<II')}
    icon_new = rows(M.ICON_TABLE, NV, '<II')
    icon_new = icon_new[:INS] + [(v, icon_of[model_of(v)]) for v in NEW] + icon_new[INS:]
    icon_addr = put(b''.join(struct.pack('<II', *r) for r in icon_new), 'icon table, 46 x 8 B')
    for psite, csite in M.ICON_DESC:
        set_u32(psite, icon_addr, 'icon table')
        edits[hex(csite)] = struct.pack('<I', NE).hex()
    out('K  icon table -> %s, both descriptors 40 -> 46\n' % hex(icon_addr))

# ================================================================================ 5. nothing is left pointing into a freed table
def references_into(lo, hi):
    """Addresses of every 32-bit word in the image, outside lo..hi, whose value lies in lo..hi."""
    found, dot = [], re.DOTALL
    for page in range(lo >> 16, ((hi - 1) >> 16) + 1):
        a = lo if page == lo >> 16 else page << 16
        b = hi if page == (hi - 1) >> 16 else (page + 1) << 16
        high = bytes([page & 0xff, page >> 8 & 0xff])           # value bytes 2 and 3 (little endian)
        for b1 in range((a >> 8) & 0xff, (((b - 1) >> 8) & 0xff) + 1):
            for m in re.finditer(b'.' + re.escape(bytes([b1]) + high), img, dot):
                o = m.start()
                if lo <= struct.unpack_from('<I', img, o)[0] < hi and not lo <= o + B < hi:
                    found.append(o + B)
    return found


spans = sorted((int(a, 16), int(a, 16) + len(bytes.fromhex(v))) for a, v in edits.items())


def covered(site):
    """An edit rewrites all four bytes of the word at site."""
    return any(a <= site and site + 4 <= b for a, b in spans)


left, seen = [], set()
for lo, hi, g, what in FREED0:
    for site in references_into(lo, hi):
        if covered(site) or site in M.COINCIDENCES:
            continue
        left.append('%s -> %s (%s)' % (hex(site), hex(lo), what))
        seen.add(site)
if left:
    fail('%d words point into freed tables and are neither repointed nor known byte coincidences: %s'
         % (len(left), '; '.join(left[:8])))
out('every pointer into an old table (base or interior) is repointed; %d byte coincidences on record\n' % len(M.COINCIDENCES))

json.dump(edits, open(sys.argv[2], 'w'), indent=0)
out('\nedits: %d, bytes: %d\n' % (len(edits), sum(len(bytes.fromhex(v)) for v in edits.values())))
for a, w in sorted(used.items(), key=lambda x: int(x[0], 16)):
    out('  new block @%s  %s\n' % (a, w))
out('free left: %s\n' % [(hex(a), b - a) for a, b, _, _ in FREED if b - a >= 4])
