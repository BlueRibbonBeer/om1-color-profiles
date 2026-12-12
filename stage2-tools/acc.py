"""stage 4: from exec traces (GUI segment), list where given settings are read or written and from which call site.
    IDS=615,616 python -I acc.py <trace.jsonl> [...]      IDS=921,922 acc.py ...
The traces cover the GUI segment only, so the settings-library stubs are not in them: a call site is a traced
instruction that is a CALL to one of the stubs (from the instruction table) with the id in d0.
"""
import json, os, sys
from collections import Counter
import numpy as np
IDS = {int(x) for x in os.environ.get('IDS', '615,616').split(',')}
REC = np.dtype([('addr', '<u4'), ('len', 'u1'), ('b0', 'u1'), ('b1', 'u1'), ('kind', 'u1'), ('pad', 'u1'), ('target', '<u4')])
t = np.fromfile('//wsl.localhost/Ubuntu/srv/s0/e146.tbl', dtype=REC)
STUBS = {0x603e63fb: 'getter', 0x603e640d: 'setter1', 0x603e6416: 'setter2', 0x6040b60c: 'rawget', 0x6040b65f: 'rawset', 0x603e94a4: 'dispA', 0x603e94bd: 'dispB'}
site_stub = {}
for stub in STUBS:
    for a in t['addr'][t['target'] == stub]:
        site_stub[int(a)] = STUBS[stub]
for p in sys.argv[1:]:
    cnt = Counter(); n = 0
    with open(p, encoding='utf-8') as f:
        for ln in f:
            if not ln.startswith('{'):
                continue
            k = ln.find('"pc":"')
            pc = int(ln[k + 6:ln.index('"', k + 6)], 16)
            n += 1
            if pc in site_stub:
                d0 = int(ln[ln.find('"d0":"') + 6:ln.index('"', ln.find('"d0":"') + 6)], 16) & 0xFFFF
                if d0 in IDS:
                    cnt[(site_stub[pc], d0, pc)] += 1
    print('=== %s (%d lines)' % (p, n))
    for (stub, sid, site), k in sorted(cnt.items(), key=lambda kv: (kv[0][1], kv[0][0], kv[0][2])):
        print('   %-8s id %d  call site 0x%08x  x%d' % (stub, sid, site, k))
