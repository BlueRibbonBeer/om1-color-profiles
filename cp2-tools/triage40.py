"""Triage immediates 39/40/41 in the linear disassembly: which sites sit in picture-mode code?

    python triage40.py <dis-*.txt> [value,value,...]
A site is flagged when its window (+-45 instructions) names a picture-mode table / descriptor address,
loads setting id 111 (mov 111,dN) or calls one of the picture-mode helper routines.
"""
import collections
import re
import sys

KNOWN = {  # runtime address: name
    0x605e7010: 'values111', 0x605e7274: 'values504', 0x605e7314: 'values505',
    0x605ecaa8: 'records111', 0x605ef0e8: 'records504', 0x605efae8: 'records505',
    0x605aefdc: 'mask1', 0x605af07c: 'mask2', 0x605af11c: 'mask3', 0x605af1bc: 'mask4', 0x605af25c: 'mask5', 0x605af2fc: 'clause-tab',
    0x6151c2b4: 'lbl1', 0x6151efa4: 'lbl2', 0x615765f4: 'lbl3',
    0x6151da24: 'ord1', 0x6151f9cc: 'ord2', 0x615216f0: 'ord3', 0x61522fe8: 'ord4',
    0x61600fe8: 'avail2', 0x61601588: 'icon', 0x61601bbc: 'icondesc1', 0x61601c64: 'icondesc2',
    0x614edb30: 'page1', 0x61549c84: 'page2', 0x614edd10: 'page1-movie', 0x61549e64: 'page2-movie',
    0x615182ec: 'ptbl-label', 0x61518670: 'ptbl-iconA', 0x615189ec: 'ptbl-iconB', 0x61518d58: 'ptbl-desc', 0x61518f38: 'art-list',
    0x614fe7f0: 'car-pm', 0x61506c28: 'car-scp', 0x61506c38: 'car-scp+16', 0x61506f34: 'car-scp+780',
    0x605cebfc: 'avail1', 0x614f0418: 'page1-desc', 0x6154c174: 'page2-desc', 0x6151b098: 'jump-tab', 0x6151e256: 'obj-template?',
    0x6151c634: 'tbl28', 0x615061f4: 'scp-grid', 0x605cefe0: 'ptr-by-value',
}
HELPERS = {0x611b7e15: 'lbl-by-value', 0x611b7e2f: 'ord-by-value', 0x611b7e49: 'row12-by-value', 0x611b7dfc: 'row16-by-value',
           0x611b7c31: 'scp-next', 0x611b7ce1: 'scp-prev', 0x611b7211: 'idx-flag', 0x611b632c: 'ord-by-value2', 0x611c8d4f: 'idx-byte'}

LINE = re.compile(r'^\s*([0-9a-f]+):\s+((?:[0-9a-f]{2} )+)\s*(\S+)\s*(.*)$')
want = [int(x) for x in (sys.argv[2].split(',') if len(sys.argv) > 2 else ['40', '39', '41'])]
out = sys.stdout.write
for path in sys.argv[1:2]:
    ins = []
    for ln in open(path, errors='replace'):
        m = LINE.match(ln)
        if not m:
            continue
        addr = int(m.group(1), 16)
        ops = m.group(4).split('#')[0].strip()
        ins.append((addr, m.group(2).replace(' ', ''), m.group(3), ops))
    out('%s: %d instructions\n' % (path, len(ins)))
    hits = []
    for i, (addr, raw, mn, ops) in enumerate(ins):
        if mn not in ('cmp', 'mov', 'movi', 'add', 'sub'):
            continue
        m = re.match(r'^(-?\d+)\s*,\s*(d\d|a\d)$', ops)
        if not m:
            continue
        v = int(m.group(1))
        if v not in want:
            continue
        if mn == 'mov' and re.match(r'^(d\d|a\d)$', ops.split(',')[0]):
            continue
        if 'sp' in ops:
            continue            # stack frames
        lo, hi = max(0, i - 40), min(len(ins), i + 41)
        w = ins[lo:hi]
        names = set()
        for a2, raw2, mn2, ops2 in w:
            for mm in re.finditer(r'\b(\d{9,10})\b', ops2):
                n = KNOWN.get(int(mm.group(1)))
                if n:
                    names.add(n)
            if mn2 in ('call', 'jmp') and ops2.startswith('0x'):
                n = HELPERS.get(int(ops2.split(',')[0], 16))
                if n:
                    names.add('call:' + n)
            if mn2 == 'mov' and re.match(r'^111,d\d$', ops2):
                names.add('id111')
            if mn2 == 'mov' and re.match(r'^(504|505|896|902|967|361|1710),d\d$', ops2):
                names.add('id' + ops2.split(',')[0])
        if names:
            hits.append((addr, mn, ops, sorted(names), i))
    out('%d sites with immediate %s\n' % (len(hits), want))
    for addr, mn, ops, names, i in hits:
        if names:
            ctx = ' ; '.join('%x %s' % (ins[k][0], ins[k][3]) for k in range(max(0, i - 6), i + 3))
            out('%x  %-5s %-10s  %s\n      %s\n' % (addr, mn, ops, ' '.join(names), ctx[:330]))
