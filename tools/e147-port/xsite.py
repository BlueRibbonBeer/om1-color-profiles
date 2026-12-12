#!/usr/bin/env python3
"""Map the places the E146->E143 port changed to their counterparts in other builds.

    python -I xsite.py SITES.txt [--out MAP.json]

SITES.txt: one runtime address (0x...) per line (the first byte of each changed
instruction or data byte in stock E146 v1.3; '#' starts a comment). For each site
the stock E146 function is shape-matched (stage0-tools/fwidx.py) in E147 and E143,
the two token streams are aligned, and the counterpart instruction is reported
with its bytes. Output: one block per site, and a JSON list for later tools.

Images: stock E146 v1.3 / E147 / E143 main blocks (e147port-out/blk). The
instruction tables are the project's (WSL /srv/s0/<img>.tbl); the e146 table was
tokenised from the old third-party port, which equals stock E146 outside a few
cave regions that hold none of the sites.
"""
import argparse
import difflib
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
OMS = HERE.parent
sys.path.insert(0, str(OMS / 'stage0-tools'))
import fwidx  # noqa: E402

BLK = OMS / 'e147port-out' / 'blk'
# the stock images of this work area (fwidx's defaults point at older copies)
for _t in ('e146', 'e143'):
    fwidx.BINS[_t] = str(BLK / f'{_t}_blk0.bin')
IMGS = {}


def image(tag):
    if tag not in IMGS:
        IMGS[tag] = np.frombuffer((BLK / f'{tag}_blk0.bin').read_bytes(), dtype=np.uint8)
    return IMGS[tag]


def bytes_at(tag, addr, n):
    off = addr - fwidx.BASE
    return bytes(image(tag)[off:off + n])


def align_index(tok, tok2, i):
    """index in tok2 of the token aligned to tok[i] (or the nearest before it)"""
    sm = difflib.SequenceMatcher(None, [int(x) for x in tok], [int(x) for x in tok2], autojunk=False)
    for a, b, n in sm.get_matching_blocks():
        if a <= i < a + n:
            return b + (i - a), True
    best = None
    for a, b, n in sm.get_matching_blocks():
        if n and a + n <= i:
            best = b + n - 1
    return best, False


def shape(ref, img, e, K=16, maxc=40):
    """fwidx.shape() that skips candidates whose tokens cannot be read"""
    tok = ref.func_tokens(e)
    out = []
    for i in fwidx.find(img, tok, K):
        f = img.entry(int(img.a[i]))
        if f is None:
            continue
        try:
            t2 = img.func_tokens(f)
            s, r = fwidx.score(tok, t2)
        except TypeError:
            continue
        out.append((f, s, r))
    out.sort(key=lambda x: (-x[1], -min(x[2], 1 / x[2])))
    return out[:maxc]


def main():
    import warnings
    warnings.simplefilter('ignore')
    ap = argparse.ArgumentParser()
    ap.add_argument('sites')
    ap.add_argument('--out')
    a = ap.parse_args()
    E146, E147, E143 = fwidx.Img('e146'), fwidx.Img('e147'), fwidx.Img('e143')
    sites = [int(x.split('#')[0].split()[0].strip(), 16) for x in Path(a.sites).read_text().splitlines()
             if x.split('#')[0].split()]
    out = []
    for s in sites:
        e = E146.entry(s)
        if e is None or E146.index(s) < 0:
            print(f'== {s:#010x}: not an instruction boundary in the e146 table (entry {e and hex(e)})')
            out.append(dict(site=s, note='no boundary', entry=e))
            continue
        tok = E146.func_tokens(e)
        if tok is None or E146.index(s) < 0:
            print(f'== {s:#010x}: not inside an indexed function (data area) - handle by pattern')
            out.append(dict(site=s, note='data'))
            continue
        i0 = E146.index(e)
        i = E146.index(s) - i0
        rec = dict(site=s, entry=int(e), ntok=len(tok), index=i,
                   e146_len=int(E146.t['len'][i0 + i]), e146_bytes=bytes_at('e146', s, 8)[:int(E146.t['len'][i0 + i])].hex())
        for name, img in (('e147', E147), ('e143', E143)):
            cands = shape(E146, img, e)
            if not cands:
                rec[name] = None
                continue
            f, share, ratio = cands[0]
            tok2 = img.func_tokens(f)
            j, exact = align_index(tok, tok2, i)
            if j is None:
                rec[name] = dict(entry=int(f), share=share, ratio=ratio, note='no alignment')
                continue
            k = img.index(int(f)) + j
            ln = int(img.t['len'][k])
            rec[name] = dict(entry=int(f), share=round(share, 3), ratio=round(ratio, 2), exact=exact,
                             addr=int(img.a[k]), len=ln, bytes=bytes_at(name, int(img.a[k]), ln).hex(),
                             second=(cands[1][0], round(cands[1][1], 3)) if len(cands) > 1 else None)
        out.append(rec)
        r7, r3 = rec.get('e147'), rec.get('e143')
        print(f"== site {s:#010x} in E146 fn {e:#010x} ({len(tok)} tok, idx {i}): {rec['e146_bytes']}")
        for name, r in (('E147', r7), ('E143', r3)):
            if not r or 'addr' not in r:
                print(f'     {name}: no counterpart ({r})')
            else:
                print(f"     {name}: {r['addr']:#010x} in fn {r['entry']:#010x} share {r['share']} ratio {r['ratio']} "
                      f"{'exact' if r['exact'] else 'NEAREST'}: {r['bytes']}")
    if a.out:
        Path(a.out).write_text(json.dumps(out, indent=1))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
