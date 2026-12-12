"""Summarise an execution trace (jsonl from exec_trace.py): which code it ran, in order, grouped into ranges.

    python exec_summary.py <trace.jsonl> [lo hi [lo hi ...]]      (pc windows to report in detail; default: all)
Prints, for each window, the code ranges touched in order of first execution, with hit counts, and the
call-target candidates (pcs that are the first of a run reached right after a call opcode).
"""
import collections
import json
import sys

path = sys.argv[1]
wins = []
a = sys.argv[2:]
while len(a) >= 2:
    wins.append((int(a[0], 16), int(a[1], 16)))
    a = a[2:]
if not wins:
    wins = [(0, 1 << 32)]
order = []                                   # pcs in order of first execution
seen = set()
cnt = collections.Counter()
after_call = collections.Counter()            # pcs executed right after a call/_calls opcode
prev = None
n = 0
for ln in open(path):
    d = json.loads(ln)
    n += 1
    pc = int(d['pc'], 16)
    cnt[pc] += 1
    if pc not in seen:
        seen.add(pc)
        order.append(pc)
    if prev is not None and prev[0] in (0xcd, 0xdd, 0xf0, 0xf1) and (prev[0] in (0xcd, 0xdd) or prev[1] in (0x00, 0x01, 0x02, 0x03)):
        after_call[pc] += 1
    prev = (d['op'], int(d.get('psw', '0'), 16) & 0xff)
print('%d instructions, %d distinct pcs' % (n, len(seen)))
for lo, hi in wins:
    ps = [p for p in order if lo <= p < hi]
    print('=== window %s..%s: %d distinct pcs' % (hex(lo), hex(hi), len(ps)))
    # group into ranges with gaps <= 16
    i = 0
    out = []
    while i < len(ps):
        j = i
        while j + 1 < len(ps) and ps[j + 1] - ps[j] <= 16:
            j += 1
        tot = sum(cnt[p] for p in ps[i:j + 1])
        out.append('%x-%x(%d)' % (ps[i], ps[j], tot) if ps[j] != ps[i] else '%x(%d)' % (ps[i], tot))
        i = j + 1
    for k in range(0, len(out), 6):
        print('   ' + '  '.join(out[k:k + 6]))
