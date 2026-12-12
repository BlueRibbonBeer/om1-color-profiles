#!/usr/bin/env python3
"""Apply cp_build.py's edits to a main code block and verify the result in depth.

    python cp_apply.py <base_main.bin> <edits.json> <out_main.bin>

Refuses on: an edit that changes a byte outside the image, overlapping edits, an edit outside the old
tables' exact extents or off the code sites the map names, a post-apply check failure. The post-apply
checks re-derive everything from the RESULT, not from the builder's intentions: every extended table is
read back through the very code sites / descriptors the firmware uses, its rows must be in the new value
order, the counts must match the tables they name, every stock row must be byte-identical to the base
image's, and no pointer may be left aimed at an old table that was written over.
"""
import json
import re
import struct
import sys

sys.path.insert(0, '.')
import e146_pmode_map as M

base, edits_path, outp = sys.argv[1:4]
orig = open(base, 'rb').read()
assert len(orig) == 0x1ffffc0, 'not a main code block'
img = bytearray(orig)
edits = {int(k, 16): bytes.fromhex(v) for k, v in json.load(open(edits_path)).items()}
out = sys.stdout.write
B = M.BASE


def fail(msg):
    raise SystemExit('REFUSED: ' + msg)


def fail_if(cond, msg):
    if cond:
        fail(msg)


NV, NEW, NE, INS = M.N_MODES, M.NEW_VALUES, M.N_EXT, M.INS
EXPECT = M.VALUES[:INS] + NEW + [M.VALUES[INS]]          # the 46 values in their new order
AV1, PM_CAR = 0x605cebfc, 0x614fe7f0
MASKS = (0x605aefdc, 0x605af07c, 0x605af11c, 0x605af1bc, 0x605af25c)

# ---- the old tables' exact extents: the only places data bytes may change
FREED = [
    (M.D504['rec'], M.D505['rec'] + 2560), (M.D504['val'], M.D505['val'] + 160), (M.D111['rec'], M.D111['rec'] + 2560),
    (0x605aefdc, 0x605aefdc + 160), (0x605af07c, 0x605af2fc),
    (M.LBL_TABLE, M.LBL_TABLE + 536), (M.LBL2, M.LBL2 + 536), (M.LBL3, M.LBL3 + 536),
    (M.CAR_TABLE, M.CAR_TABLE + 20 * NV), (PM_CAR, PM_CAR + 20 * NV),
    (0x614edb30, 0x614edb30 + 12 * NV), (0x61549c84, 0x61549c84 + 12 * NV),
    (AV1, AV1 + 8 * 53), (M.AVAIL2, M.AVAIL2 + 8 * NV),
] + [(tbl, tbl + 12 * NV) for tbl, _ in M.PTBL] + [(M.ICON_TABLE, M.ICON_TABLE + 8 * NV)]

# ---- the code / descriptor sites: the only other places bytes may change
CODE = {}
for sid in (111, 504, 505):                                   # {records, values, bytes} of the three descriptors
    for i in range(M.DESC_N):
        o = M.DESC_DB + 20 * i
        if struct.unpack_from('<H', orig, o - B)[0] == sid:
            CODE[o + 4] = 10
CLAUSES = []                                                  # every clause carrying the picture-mode mask
for mp in MASKS:
    needle, j = struct.pack('<I', mp), 0
    while True:
        j = orig.find(needle, j)
        if j < 0:
            break
        ca = j + B - 8
        cp, cn, rid, mp2, mn, z = struct.unpack_from('<IHHIHH', orig, ca - B)
        if mp2 == mp and mn == NV and 0 < cn <= 32:
            CODE[ca + 8] = 6
            CLAUSES.append(ca)
        j += 1
assert len(CLAUSES) == 27, len(CLAUSES)
CODE[M.GROUP_111] = 14
for psite, csite in M.LBL_SITES:
    CODE[psite], CODE[csite] = 4, 1
for psite in M.CAR_SCP_PTRS + [p for p, _ in M.CAR_SCP_PTRS_OFF] + [M.CAR_SCP_LAST] + M.CAR_PM_PTRS + \
        [p for p, _ in M.CAR_PM_PTRS_OFF] + [M.AVAIL2_PTR, 0x603f3d16]:
    CODE[psite] = 4
for csite in M.CAR_SCP_COUNTS + [M.CAR_SCP_LAST_INDEX, M.CAR_PM_COUNT, M.AVAIL2_COUNT]:
    CODE[csite + 1] = 1
CODE[0x603f3d28] = 1
for site in (0x611a3bab, 0x611a3bbf, 0x611a3e54, 0x611a64cd):
    CODE[site] = 1
for desc_site, _ in M.PM_PAGE:
    CODE[desc_site + 2], CODE[desc_site + 4] = 2, 4
for k in range(3):
    CODE[M.PTBL_DESC + 8 + 12 * k], CODE[M.PTBL_DESC + 12 + 12 * k] = 4, 4
for psite, csite in M.ICON_DESC:
    CODE[psite], CODE[csite] = 4, 4

# ---- 1. every edit is a permitted, non-overlapping, non-empty change
spans = []
for a, data in sorted(edits.items()):
    fail_if(a - B < 0 or a - B + len(data) > len(img), 'edit %s outside the image' % hex(a))
    fail_if(not any(lo <= a and a + len(data) <= hi for lo, hi in FREED) and CODE.get(a) != len(data),
            'edit %s (%d B) is neither inside an old table nor a named code site' % (hex(a), len(data)))
    fail_if(orig[a - B:a - B + len(data)] == data, 'edit %s changes nothing' % hex(a))
    spans.append((a, a + len(data)))
spans.sort()
for (a0, a1), (b0, b1) in zip(spans, spans[1:]):
    fail_if(b0 < a1, 'edits overlap at %s' % hex(b0))

# ---- 2. apply
for a, data in edits.items():
    img[a - B:a - B + len(data)] = data


# ---- 3. verify, reading the result back through the firmware's own pointer/count sites
def R(a, n):
    return bytes(img[a - B:a - B + n])


def S(a, n):
    return orig[a - B:a - B + n]


def u32(a):
    return struct.unpack_from('<I', R(a, 4))[0]


def rows(addr, n, fmt):
    s = struct.calcsize(fmt)
    return [struct.unpack_from(fmt, R(addr, n * s), k * s) for k in range(n)]


def stock_rows(addr, n, fmt):
    """The same read on the BASE image: an old table's bytes in the result may have been reused."""
    s = struct.calcsize(fmt)
    return [struct.unpack_from(fmt, S(addr, n * s), k * s) for k in range(n)]


def check_table(name, ptr, count, stride, key, stock_ptr, stock_count, stock_fmt, key_off=0):
    """The table reached through ptr/count holds the 46 values in order, and its stock rows are byte-exact.
    Returns False when this table was left as stock."""
    if ptr == stock_ptr and count == stock_count:
        return False
    fail_if(count != NE, '%s: count is %d, not %d' % (name, count, NE))
    got = [struct.unpack_from(key, R(ptr + stride * k + key_off, struct.calcsize(key)))[0] for k in range(NE)]
    fail_if(got != EXPECT, '%s: rows are not the 46 values in order: %s' % (name, got))
    old, new = stock_rows(stock_ptr, stock_count, stock_fmt), rows(ptr, NE, stock_fmt)
    fail_if(new[:INS] != old[:INS] or new[INS + len(NEW):] != old[INS:], '%s: a stock row changed' % name)
    if ptr == stock_ptr:                                   # extended in place: nothing may lie past the new end
        fail_if(R(ptr + stride * NE, 16) != S(ptr + stride * NE, 16), '%s: wrote past the table' % name)
    return True


# descriptors agree, resolve, and the records are index-aligned with the values
seen = {}
for sid in (111, 504, 505):
    for i in range(M.DESC_N):
        o = M.DESC_DB + 20 * i
        if struct.unpack_from('<H', img, o - B)[0] == sid:
            seen[sid] = struct.unpack_from('<IIH', img, o - B + 4)
assert len(set(seen.values())) == 1, 'descriptors disagree: %s' % seen
rec, val, nbytes = seen[111]
fail_if(nbytes != NE * 64, 'descriptor bytes %d' % nbytes)
fail_if(list(struct.unpack_from('<%dI' % NE, img, val - B)) != EXPECT, 'values are not the 46 in order')
srec = M.desc_record(orig, 111)[0]
stock_recs = {v: S(srec + 64 * k, 64) for k, v in enumerate(M.VALUES)}
for k, v in enumerate(EXPECT):
    # a stock mode keeps its own record; a new one gets {value, 0, 0, 0}: word 0 is the raw value written into
    # setting 111 and the displayed value is the reverse lookup of that raw value through word 0, so a copy of
    # another mode's record would select THAT mode (54..59 are not raw modes the engine knows: see cp_build.py)
    want = stock_recs[v] if v in stock_recs else struct.pack('<4I', v, 0, 0, 0) + bytes(48)
    fail_if(R(rec + 64 * k, 64) != want, 'record %d (%d) is not its stock record / {value, 0, 0, 0}' % (k, v))
out('descriptors: records @%s, values @%s, %d entries in order, every record byte-exact\n' % (hex(rec), hex(val), NE))

# rule masks: every clause that carried the picture-mode mask names a 46-pair mask, stock mappings intact
n_mask = 0
for ca in CLAUSES:
    mp, mn = struct.unpack_from('<IH', img, ca + 8 - B)
    smp, smn = struct.unpack_from('<IH', orig, ca + 8 - B)
    if (mp, mn) == (smp, smn):
        continue                                          # group B off
    n_mask += 1
    pairs = rows(mp, mn, '<HH')
    fail_if(mn != NE or [p[0] for p in pairs] != EXPECT, 'rule mask %s: %d pairs, values %s' % (hex(mp), mn, [p[0] for p in pairs][:8]))
    old = dict(stock_rows(smp, smn, '<HH'))
    new = dict(pairs)
    for v in M.VALUES[:INS] + M.VALUES[INS:]:
        fail_if(new[v] != old[v], 'rule mask %s: stock mapping of %d changed (%s -> %s)' % (hex(mp), v, old[v], new[v]))
    for v in NEW:                                         # itself where its model maps to itself, else the model's
        model = M.V_COLOR_CREATOR if v in M.CP else M.V_MONOCHROME
        fail_if(new[v] not in ((v if old[model] == model else old[model]), 1),
                'rule mask %s: value %d maps to %s (%s maps to %s)' % (hex(mp), v, new[v], model, old[model]))
out('rules: %d clauses carry a 46-pair mask in the new order, stock mappings intact\n' % n_mask)

g = struct.unpack_from('<7H', img, M.GROUP_111 - B)
fail_if(g[:4] != M.GROUP_111_WORDS[:4] or g[6] != 3200 or (g[4], g[5]) not in ((0, 0), (M.CC2_SELECT, M.MONO_SELECT)), 'group 111: %s' % (g,))
out('group 111: %s\n' % (g,))

# label tables, each read back through its own pointer/count site
n_lbl = 0
for psite, csite in M.LBL_SITES:
    p, c = u32(psite), R(csite, 1)[0]
    sp, sc = struct.unpack_from('<I', S(psite, 4))[0], S(csite, 1)[0]
    if (p, c) == (sp, sc):
        continue
    t = rows(p, 73, '<II')
    fail_if(c != 73 or t[:67] != stock_rows(sp, 67, '<II'), 'label table at %s (count %d) is not the stock 67 rows followed by new rows' % (hex(p), c))
    fail_if([r[0] for r in t[67:]] != NEW, 'label table at %s: the six new rows are not 54..59' % hex(p))
    ids = dict(t)
    if sp == M.LBL3:                                      # {value, artwork id}: the stock modes' artwork
        art = dict(stock_rows(sp, 67, '<II'))
        fail_if([ids[v] for v in NEW] != [art[M.V_COLOR_CREATOR if v in M.CP else M.V_MONOCHROME] for v in NEW],
                'label table 3 at %s: the new artwork ids' % hex(p))
    else:
        fail_if([ids[v] for v in M.CP] != M.TEXT_CP or [ids[v] for v in M.MONO] != M.TEXT_MONO, 'label table at %s: the new names' % hex(p))
    n_lbl += 1
out('label tables: %d sites -> the stock 67 rows + Color Profile 1-3 / Monochrome Profile 1-3 (names; artwork), count 73\n' % n_lbl)

if check_table('SCP carousel', u32(M.CAR_SCP_PTRS[0]), R(M.CAR_SCP_COUNTS[0] + 1, 1)[0], 20, '<I', M.CAR_TABLE, NV, '<5I', 4):
    p = u32(M.CAR_SCP_PTRS[0])
    fail_if(any(u32(s) != p for s in M.CAR_SCP_PTRS) or any(u32(s) != p + off for s, off in M.CAR_SCP_PTRS_OFF), 'SCP carousel: a base or interior reference was not repointed')
    fail_if(u32(M.CAR_SCP_LAST) != p + (NE - 1) * 20 or R(M.CAR_SCP_LAST_INDEX + 1, 1) != bytes([NE - 1]), 'SCP carousel: the sentinel row pointer / last index')
    fail_if(any(R(s + 1, 1) != bytes([NE]) for s in M.CAR_SCP_COUNTS), 'SCP carousel: a `cmp 40` bound was not raised')
    av = dict(stock_rows(AV1, 53, '<II'))
    for r in rows(p, NE, '<5I')[INS:INS + len(NEW)]:
        fail_if(r != (0, r[1], 0, 0, av[M.V_COLOR_CREATOR if r[1] in M.CP else M.V_MONOCHROME]), 'SCP carousel: new row %s' % (r,))
    out('SCP carousel: 46 rows in order, 5 base + 3 interior references, sentinel row, 4 bounds, last index\n')

if check_table('PM carousel', u32(M.CAR_PM_PTRS[0]), R(M.CAR_PM_COUNT + 1, 1)[0], 20, '<I', PM_CAR, NV, '<5I'):
    p = u32(M.CAR_PM_PTRS[0])
    fail_if(any(u32(s) != p for s in M.CAR_PM_PTRS) or any(u32(s) != p + off for s, off in M.CAR_PM_PTRS_OFF), 'PM carousel: a base or interior reference was not repointed')
    out('PM carousel: 46 rows in order, 4 base + 1 interior references, count\n')

for desc_site, tbl in M.PM_PAGE:
    cnt, p = struct.unpack_from('<HI', R(desc_site + 2, 6))
    if (cnt, p) == (NV, tbl):
        continue
    fail_if(cnt != NE, 'PM page descriptor %s: count %d' % (hex(desc_site), cnt))
    check_table('PM page table %s' % hex(tbl), p, cnt, 12, '<I', tbl, NV, '<3I')
    fail_if(R(tbl + 12 * NV, 12 * 13) != S(tbl + 12 * NV, 12 * 13) or R(desc_site + 8, 8) != S(desc_site + 8, 8),
            'PM page table %s: the movie rows of setting 0x60c or their descriptor changed' % hex(tbl))
    out('PM page table %s -> %s: 46 still rows in order, movie rows untouched\n' % (hex(tbl), hex(p)))

for k, (tbl, kind) in enumerate(M.PTBL):
    p, c = struct.unpack_from('<II', R(M.PTBL_DESC + 8 + 12 * k, 8))
    if (p, c) == (tbl, NV):
        continue
    t = rows(p, NE, '<IHHI')
    fail_if(c != NE or [r[0] for r in t] != EXPECT, 'page table (%s): count %d' % (kind, c))
    old = stock_rows(tbl, NV, '<IHHI')
    fail_if(t[:INS] != old[:INS] or t[INS + len(NEW):] != old[INS:], 'page table (%s): a stock row changed' % kind)
    fail_if(R(tbl + 12 * NV, 48) != S(tbl + 12 * NV, 48), 'page table (%s): wrote past the table' % kind)
    new = t[INS:INS + len(NEW)]                    # the tiles are drawn from these rows: a 0 draws nothing
    ids = dict((r[0], r[2]) for r in new)
    if kind == 'label':
        fail_if([ids[v] for v in M.CP] != M.TEXT_CP or [ids[v] for v in M.MONO] != M.TEXT_MONO, 'page label table: the new rows do not name Color/Monochrome Profile 1-3')
    else:
        stock = dict((r[0], r[2]) for r in old)
        fail_if(any(ids[v] != stock[M.V_COLOR_CREATOR if v in M.CP else M.V_MONOCHROME] or ids[v] == 0 for v in NEW), 'page icon table (%s): a new row has no icon' % kind)
    out('page table (%s) -> %s: 46 rows in order, the new rows with their %s\n' % (kind, hex(p), 'names' if kind == 'label' else 'icons'))

p0, c0 = u32(M.ICON_DESC[0][0]), u32(M.ICON_DESC[0][1])
if (p0, c0) != (M.ICON_TABLE, NV):
    t = rows(p0, c0, '<II')
    fail_if(c0 != NE or [r[0] for r in t] != EXPECT or t[:INS] != stock_rows(M.ICON_TABLE, NV, '<II')[:INS], 'icon table -> %s count %d' % (hex(p0), c0))
    for psite, csite in M.ICON_DESC[1:]:
        fail_if((u32(psite), u32(csite)) != (p0, NE), 'icon descriptor %s disagrees' % hex(psite))
    out('icon table -> %s: 46 rows in order, both descriptors\n' % hex(p0))

avp, avc = u32(0x603f3d16), R(0x603f3d28, 1)[0]
if (avp, avc) != (AV1, 53):
    t = rows(avp, avc, '<II')
    fail_if(t[:53] != stock_rows(AV1, 53, '<II') or avc != 59 or sorted(r[0] for r in t[53:]) != NEW, 'availability table -> %s count %d' % (hex(avp), avc))
    out('availability table: 53 -> 59 rows, the stock rows first and untouched\n')
if check_table('availability table 2', u32(M.AVAIL2_PTR), R(M.AVAIL2_COUNT + 1, 1)[0], 8, '<I', M.AVAIL2, NV, '<II'):
    out('availability table 2: 46 rows in order\n')

counts = [R(s, 1)[0] for s in (0x611a3bab, 0x611a3bbf, 0x611a3e54, 0x611a64cd)]
fail_if(counts not in ([NV] * 4, [NE] * 4), 'actuator counts: %s' % counts)
if counts[0] == NE:
    out('actuator: 4 count sites -> 46\n')

# the focus-stacking unlock of the base is still in place
assert img[0x608fd3f2 - B:0x608fd3f2 - B + 2] == bytes.fromhex('cbcb'), 'focus stacking patch lost'


# no pointer is left aimed at an old table that was written over
def references_into(lo, hi):
    found, dot = [], re.DOTALL
    for page in range(lo >> 16, ((hi - 1) >> 16) + 1):
        a = lo if page == lo >> 16 else page << 16
        b = hi if page == (hi - 1) >> 16 else (page + 1) << 16
        high = bytes([page & 0xff, page >> 8 & 0xff])
        for b1 in range((a >> 8) & 0xff, (((b - 1) >> 8) & 0xff) + 1):
            for m in re.finditer(b'.' + re.escape(bytes([b1]) + high), img, dot):
                o = m.start()
                if lo <= struct.unpack_from('<I', img, o)[0] < hi and not lo <= o + B < hi:
                    found.append(o + B)
    return found


blobs = [(a, a + len(d)) for a, d in edits.items() if any(lo <= a and a + len(d) <= hi for lo, hi in FREED)]
for lo, hi in FREED:
    if R(lo, hi - lo) == S(lo, hi - lo):
        continue                                    # left as stock: its references are still valid
    stale = []
    for s in set(references_into(lo, hi)):
        if s in M.COINCIDENCES:
            continue
        v = struct.unpack_from('<I', img, s - B)[0]
        if not any(a <= v < b for a, b in blobs):   # aimed at a new table placed here: that is the point
            stale.append(hex(s))
    fail_if(stale, 'the overwritten table %s..%s is still referenced from %s' % (hex(lo), hex(hi), ' '.join(sorted(stale)[:6])))
out('no pointer is left aimed at an overwritten table, only at the new tables placed there\n')

changed = sum(1 for a, b in zip(orig, img) if a != b)
out('\nchanged bytes vs base: %d in %d edits\n' % (changed, len(edits)))
open(outp, 'wb').write(bytes(img))
out('wrote %s\n' % outp)
