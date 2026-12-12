"""stage 4: the set of functions an exec trace runs (by instruction-table entry), and set differences between traces.
    python -I fnset.py <trace> [<trace> ...] --diff <base trace>
Prints, per trace, the functions it runs that the base does not, with the number of instructions and the first pc.
"""
import bisect, json, sys
import numpy as np
REC = np.dtype([('addr', '<u4'), ('len', 'u1'), ('b0', 'u1'), ('b1', 'u1'), ('kind', 'u1'), ('pad', 'u1'), ('target', '<u4')])
t = np.fromfile('//wsl.localhost/Ubuntu/srv/s0/e146.tbl', dtype=REC)
entries = np.unique(t['target'])
def fnset(p):
    pcs = []
    with open(p, encoding='utf-8') as f:
        for ln in f:
            if ln.startswith('{'):
                k = ln.find('"pc":"')
                pcs.append(int(ln[k + 6:ln.index('"', k + 6)], 16))
    pcs = np.array(pcs, dtype=np.int64)
    idx = np.searchsorted(entries, pcs, side='right') - 1
    ent = entries[np.maximum(idx, 0)]
    u, c = np.unique(ent, return_counts=True)
    first = {}
    for e, pc in zip(ent, pcs):
        first.setdefault(int(e), int(pc))
    return {int(e): (int(n), first[int(e)]) for e, n in zip(u, c)}
args = sys.argv[1:]
base = None
if '--diff' in args:
    i = args.index('--diff'); base = fnset(args[i + 1]); args = args[:i]
for p in args:
    s = fnset(p)
    print('=== %s: %d functions' % (p, len(s)))
    items = sorted(s.items(), key=lambda kv: -kv[1][0])
    if base is not None:
        items = [kv for kv in items if kv[0] not in base]
        print('    not in the base: %d functions' % len(items))
    for e, (n, f) in items[:60]:
        print('    fn 0x%08x  %6d insns  first pc 0x%08x' % (e, n, f))
