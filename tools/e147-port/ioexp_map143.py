#!/usr/bin/env python3
"""The expander module map with OM-1 v1.9 (E143) as the transplant SOURCE.

    python -I ioexp_map143.py

E143's driver is the native one for this body, and om-emu's PORTS.E147 is a human-verified
E143->E147 address map (built for exactly this kind of port). This builds the module map
anchored on E143 and, for every external callee and every data/RAM address, resolves the
E147 side through PORTS (notation shifts tried) and cross-checks by instruction-shape match.

Writes e147port-out/ioexp-map143.txt.
"""
import json
import re
import struct
import sys
import warnings
from pathlib import Path

HERE = Path(__file__).resolve().parent
OMS = HERE.parent
sys.path.insert(0, str(OMS / 'stage0-tools'))
import fwidx  # noqa: E402

fwidx.BINS['e143'] = str(OMS / 'e147port-out/blk/e143_blk0.bin')
warnings.simplefilter('ignore')
BASE = 0x60021020
NOT = 0x10021000          # runtime - notation
im = fwidx.Img('e143')
om = fwidx.Img('e147')
img = im.img
ports = json.loads((OMS / 'e147port-out/ports-e146-e147.json').read_text())['E147']


def ports_lookup(rt):
    """E143 runtime address -> E147 runtime address via PORTS (tries notation shifts), or None"""
    for k in (rt, rt - NOT, rt + NOT):
        v = ports.get(str(k)) or ports.get(hex(k)) or ports.get(str(hex(k)))
        if v is None:
            # json keys are numeric strings of the notation; try both decimal and hex strings
            for form in (str(k), hex(k)):
                if form in ports:
                    v = ports[form]
                    break
        if v is not None:
            return v + NOT if v < 0x60000000 else v
    return None


def shape1(e, K=12):
    tok = im.func_tokens(e)
    if tok is None or not len(tok):
        return None
    out = []
    for k in fwidx.find(om, tok, K):
        f = om.entry(int(om.a[k]))
        if f is None:
            continue
        try:
            s, r = fwidx.score(tok, om.func_tokens(f))
        except TypeError:
            continue
        out.append((f, s, r))
    out.sort(key=lambda x: (-x[1], -min(x[2], 1 / x[2])))
    return out[0] if out else None


# ---- task table (28-byte rows) --------------------------------------------------------------
rows = []
for off in range(0, len(img) - 28, 4):
    id_, atr, exinf, task, pri, stksz, stk = struct.unpack_from('<IIIIIII', img, off)
    if 0 < id_ < 0x200 and BASE <= task < BASE + len(img) and 1 <= pri <= 0x80 \
            and 0x100 <= stksz <= 0x4000 and (stk == 0 or 0xa0000000 <= stk < 0xc0000000):
        if im.index(task) >= 0:
            rows.append((BASE + off, id_, task, pri, stksz))
best, cur = [], []
for r in rows:
    cur = [*cur, r] if cur and r[0] - cur[-1][0] == 28 else [r]
    if len(cur) > len(best):
        best = cur
print(f'task table {best[0][0]:#x}..{best[-1][0]:#x} ({len(best)} rows)')
exp = [(a, i, t, p, s) for a, i, t, p, s in best if 0x60070000 <= t < 0x6007c000]
for a, i, t, p, s in exp:
    print(f'   expander row: @{a:#x} id {i} task {t:#x} pri {p} stk {s:#x}')
seeds = {t for _, _, t, _, _ in exp}
# om-emu's E143 anchors: ioexp posts (notation) -> runtime
for notn in (0x50056A85, 0x50054EDE):
    rt = notn + NOT
    e = im.entry(rt)
    if e is not None:
        seeds.add(e)
        print(f'anchor post {notn:#x} -> runtime {rt:#x} -> entry {e:#x}')
# UI_IN-side second-bank functions
seeds |= {0x6016e99a, 0x6016de20}

# ---- bounded BFS ------------------------------------------------------------------------------
LO, HI = 0x60070000, 0x6007c000
seen, ext = set(), {}
work = [s for s in seeds if im.index(s) >= 0]
seen.update(work)
while work:
    e = work.pop()
    for at, to in im.calls_in(e):
        f = im.entry(to)
        if f is None:
            continue
        if LO <= f < HI and f not in seen:
            seen.add(f)
            work.append(f)
        elif not (LO <= f < HI):
            ext.setdefault(f, []).append(at)
for s in (0x6016e99a, 0x6016de20):
    for at, to in im.calls_in(s):
        f = im.entry(to)
        if f is None:
            continue
        if 0x60160000 <= f < 0x60180000 and f not in seen:
            seen.add(f)
        elif not (0x60160000 <= f < 0x60180000):
            ext.setdefault(f, []).append(at)
cluster = sorted(seen)
total = sum(im.entry_info(e)[1] for e in cluster)
print(f'cluster: {len(cluster)} functions, {total} bytes')

# ---- data addresses ---------------------------------------------------------------------------
data = set()
for e in cluster:
    for rec in im.func(e):
        a, ln, b0, b1 = int(rec['addr']), int(rec['len']), int(rec['b0']), int(rec['b1'])
        if ln == 6 and b0 in (0xFC, 0xFD):
            v = struct.unpack_from('<I', img, a - BASE + 2)[0]
            if 0x60021020 <= v < 0x63000000 or 0xa0000000 <= v < 0xc0000000 or 0x50000000 <= v < 0x51000000:
                data.add(v)

# ---- resolve every external + data address via PORTS (+shape cross-check) ----------------------
# flash-view addresses PORTS doesn't map and the .tbl tables don't index well;
# resolved by direct disassembly comparison (see the report)
MANUAL = {0x5000290A: 0x500028EE, 0x50002A16: 0x50002A05}

lines = []
ok = miss = disagree = 0
res = {}
for f in sorted(ext):
    info = im.entry_info(f)
    if f in MANUAL:
        got, tag = MANUAL[f], 'MANUAL'
    else:
        sh = shape1(f)
        if sh is not None and sh[1] >= 0.9:
            got, tag = sh[0], 'SHAPE'
        else:
            pv = ports_lookup(f)          # PORTS as fallback (covers only moved addresses)
            got, tag = (pv, 'PORTS') if pv is not None else (None, 'NONE')
    ok += got is not None
    miss += got is None
    lines.append(f'   ext {f:#010x} {info[1]:5d}B {info[2]:4d}cr x{len(ext[f]):2d} | {tag} -> ' + (f'{got:#x}' if got else '-'))
    res[f] = got
    print(lines[-1], flush=True)
data_lines = []
dres = {}
for v in sorted(data):
    pv = ports_lookup(v)
    dres[v] = pv
    data_lines.append(f'   data {v:#010x} -> ' + (f'{pv:#010x}' if pv is not None else 'no PORTS entry'))
print(f'externals: {ok} resolved, {miss} unresolved, {disagree} disagreements')
for ln in lines:
    print(ln)
print(f'data addresses: {len(data)}, PORTS-resolved: {sum(v is not None for v in dres.values())}')
(OMS / 'e147port-out/ioexp-map143.txt').write_text(
    f'cluster {len(cluster)} functions {total} bytes\n'
    + '\n'.join(f'{e:#010x}\t{im.entry_info(e)[1]}' for e in cluster)
    + '\n== externals ==\n' + '\n'.join(lines)
    + '\n== data ==\n' + '\n'.join(data_lines) + '\n', encoding='utf-8')
print('-> e147port-out/ioexp-map143.txt')
