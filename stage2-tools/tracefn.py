"""stage 2: summarise an exec trace made by cp2-tools/exec_trace.py: the functions it runs through, in order, with the
registers at each function entry.  Function entries = the call targets recorded in the instruction table.

    python -I tracefn.py <trace.jsonl> [max lines]
"""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'stage0-tools'))
import fwidx

im = fwidx.Img('e146')
lines = open(sys.argv[1], encoding='utf-8').read().splitlines()
limit = int(sys.argv[2]) if len(sys.argv) > 2 else 80
out, last = [], None
for ln in lines:
    try:
        r = json.loads(ln)
    except ValueError:
        continue
    pc = int(str(r.get('pc', '0x0')), 16)
    e = im.entry(pc)
    if e is None or e == last:
        continue
    last = e
    g = {k: int(str(r.get(k, '0x0')), 16) for k in ('d0', 'd1', 'd2', 'd3', 'a0', 'a1', 'a2', 'a3') if k in r}
    out.append((pc, e, g))
print('%d lines, %d function entries' % (len(lines), len(out)))
for pc, e, g in out[:limit]:
    print('  entry 0x%08x (from pc 0x%08x)  d0=%x d1=%x d2=%x d3=%x a0=%x a1=%x' % (
        e, pc, g.get('d0', 0), g.get('d1', 0), g.get('d2', 0), g.get('d3', 0), g.get('a0', 0), g.get('a1', 0)))
