#!/usr/bin/env python3
"""Map the IO-expander subsystem of E146: task rows, module functions, RAM, externals.

    python -I ioexp_map.py

Steps:
  1. PER_IOEXP* task-name strings -> the static task table (28-byte rows {id, atr, exinf,
     task, pri, stksz, stk}) -> the expander tasks' entry functions;
  2. bounded BFS from the task entries, the two om-emu anchors and the two UI_IN-side
     functions: grow only through callees inside the expander neighbourhoods, so the
     cluster stays the module;
  3. lists the cluster (functions, sizes), every 32-bit data address it touches (its RAM),
     and the external callees (outside the cluster) with their E147 shape-match status.
Writes e147port-out/ioexp-map.txt.
"""
import re
import struct
import sys
import warnings
from pathlib import Path

HERE = Path(__file__).resolve().parent
OMS = HERE.parent
sys.path.insert(0, str(OMS / 'stage0-tools'))
import fwidx  # noqa: E402

fwidx.BINS['e146'] = str(OMS / 'e147port-out/blk/e146_blk0.bin')
warnings.simplefilter('ignore')
BASE = 0x60021020
im = fwidx.Img('e146')
om = fwidx.Img('e147')
img = im.img

# ---- 1. task names -> task table ------------------------------------------------------------
names = {}
for m in re.finditer(rb'PER_IOEXP[A-Z0-9_]*', img):
    names.setdefault(m.group().decode(), []).append(BASE + m.start())
print('task-name strings:', {k: [hex(a) for a in v] for k, v in names.items()})
# a 28-byte row whose 'task' field (offset 12) points at code: find rows by scanning for
# any 32-bit occurrence of each name address first (the name table), then locate the task
# table by its row shape around the entries we can identify indirectly -- instead, scan the
# whole image for 28-byte rows whose +12 is a known function and whose +20 (stksz) is small;
# then keep rows near a hit of the name addresses.
name_refs = set()
for addrs in names.values():
    for a in addrs:
        needle = struct.pack('<I', a)
        i = img.find(needle)
        while i >= 0:
            name_refs.add(BASE + i)
            i = img.find(needle, i + 1)
print('32-bit refs to those names:', [hex(x) for x in sorted(name_refs)][:12])

# the static task table: rows of 28; find it by shape -- a run of rows each with
# id != 0, task = code address, pri small, stksz 0x100..0x2000
rows = []
for off in range(0, len(img) - 28, 4):
    id_, atr, exinf, task, pri, stksz, stk = struct.unpack_from('<IIIIIII', img, off)
    if 0 < id_ < 0x200 and 0x60021020 <= task < 0x60021020 + len(img) and 1 <= pri <= 0x80 \
            and 0x100 <= stksz <= 0x4000 and (stk == 0 or 0xa0000000 <= stk < 0xc0000000):
        if im.index(task) >= 0:                     # 'task' is an instruction boundary
            rows.append((BASE + off, id_, task, pri, stksz))
print(f'{len(rows)} task-table-like rows; longest run:')
# find the densest run of rows 28 bytes apart
best = []
cur = []
for r in rows:
    if cur and r[0] - cur[-1][0] == 28:
        cur.append(r)
    else:
        cur = [r]
    if len(cur) > len(best):
        best = cur
print(f'  table at {best[0][0]:#x}..{best[-1][0]:#x}, {len(best)} rows')
expander_entries = []
for a, id_, task, pri, stksz in best:
    e = im.entry(task)
    in_cluster = 0x60074000 <= task < 0x6007c000
    tag = ' <== expander neighbourhood' if in_cluster else ''
    print(f'   row @{a:#x} id {id_:3d} task {task:#010x} pri {pri:2d} stk {stksz:#x}{tag}')
    if in_cluster:
        expander_entries.append(task)
print('expander task entries:', [hex(x) for x in expander_entries])

# ---- 2. bounded BFS ---------------------------------------------------------------------------
seeds = set(expander_entries) | {0x60078ca2, 0x60077944, 0x601726fb, 0x60171b81}
CLUSTER_LO, CLUSTER_HI = 0x60074000, 0x6007c000
seen, ext = set(), {}
work = [s for s in seeds if im.index(s) >= 0]
seen.update(work)
while work:
    e = work.pop()
    for at, to in im.calls_in(e):
        f = im.entry(to)
        if f is None:
            continue
        if CLUSTER_LO <= f < CLUSTER_HI and f not in seen:
            seen.add(f)
            work.append(f)
        elif not (CLUSTER_LO <= f < CLUSTER_HI):
            ext.setdefault(f, []).append(at)
# also the two UI_IN-side functions pull in their own neighbourhood helpers
for s in (0x601726fb, 0x60171b81):
    for at, to in im.calls_in(s):
        f = im.entry(to)
        if f is None:
            continue
        if 0x60170000 <= f < 0x60180000 and f not in seen:
            seen.add(f)
            work.append(f)
        elif not (0x60170000 <= f < 0x60180000):
            ext.setdefault(f, []).append(at)
cluster = sorted(seen)
total = sum(im.entry_info(e)[1] for e in cluster)
print(f'cluster: {len(cluster)} functions, {total} bytes')
uiin_side = [e for e in cluster if 0x60170000 <= e < 0x60180000]
print(f'of which UI_IN-side: {len(uiin_side)} functions, {sum(im.entry_info(e)[1] for e in uiin_side)} bytes')

# ---- 3. data addresses the cluster touches (its RAM/tables) ----------------------------------
data = set()
for e in cluster:
    f = im.func(e)
    for rec in f:
        a, ln, b0, b1 = int(rec['addr']), int(rec['len']), int(rec['b0']), int(rec['b1'])
        if ln == 6 and b0 in (0xFC, 0xFD):
            v = struct.unpack_from('<I', img, a - BASE + 2)[0]
            if 0x60021020 <= v < 0x63000000 or 0xa0000000 <= v < 0xc0000000:
                data.add(v)
print(f'{len(data)} distinct data addresses (flash tables + RAM):')
ram = sorted(v for v in data if v >= 0xa0000000)
flash = sorted(v for v in data if 0x60021020 <= v < 0x63000000)
print('  flash:', ' '.join(hex(v) for v in flash))
print('  RAM  :', ' '.join(hex(v) for v in ram))

# ---- 4. external callees with E147 counterparts ------------------------------------------------
def shape_guarded(ref, img2, e):
    try:
        tok = ref.func_tokens(e)
        if tok is None or len(tok) == 0:
            return []
        out = []
        for k in fwidx.find(img2, tok, 16):
            f = img2.entry(int(img2.a[k]))
            if f is None:
                continue
            try:
                s, r = fwidx.score(tok, img2.func_tokens(f))
            except TypeError:
                continue
            out.append((f, s, r))
        out.sort(key=lambda x: (-x[1], -min(x[2], 1 / x[2])))
        return out[:6]
    except Exception:
        return []


print(f'{len(ext)} external callees:')
lines = []
for f in sorted(ext):
    info = im.entry_info(f)
    callers_of_f = im.callers(f)
    only_ours = all(CLUSTER_LO <= c < CLUSTER_HI or 0x60170000 <= c < 0x60180000 for c in callers_of_f)
    kind = 'MODULE?' if (info[2] <= len(callers_of_f) and only_ours) else 'api'
    m = shape_guarded(im, om, f) if im.index(f) >= 0 else []
    pair = f'{m[0][0]:#010x}({m[0][1]:.2f})' if m else 'NO-MATCH'
    lines.append(f'   {f:#010x} {info[1]:5d} B {info[2]:4d}cr x{len(ext[f]):2d} {kind:7s} | e147: {pair}')
for ln in lines:
    print(ln)
out = OMS / 'e147port-out/ioexp-map.txt'
with out.open('w', encoding='utf-8') as fh:
    fh.write(f'cluster {len(cluster)} functions {total} bytes\n')
    for e in cluster:
        i = im.entry_info(e)
        fh.write(f'{e:#010x}\t{i[1]}\t{i[2]}\n')
    fh.write('externals\n')
    fh.write('\n'.join(lines) + '\n')
print('->', out)
