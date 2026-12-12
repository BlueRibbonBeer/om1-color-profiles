"""stage 4: which physical memory changes when the probe draws one rectangle?  Hashes 64 KB blocks of 0xB7000000..0xB8000000
before and after a repaint with the table set, then reports the changed blocks and a byte histogram of their changes.
    python -I osdscan.py <port> <token> "x1,y1,w,h,style,idx,colour,O+24,O+16,O+22"
"""
import hashlib
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'stage0-tools'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'cp2-tools'))
import omdbg

TBLP, TBL = 0x62c80000, 0x62c80010
LO, HI, CH = int(os.environ.get("LO", "0xB7000000"), 16), int(os.environ.get("HI", "0xB8000000"), 16), 0x10000
port, tok = int(sys.argv[1]), sys.argv[2]
t = [int(v, 0) for v in sys.argv[3].split(',')]
rect = tuple(t + [0xffff, 0, 0xffff, 0xffff, 0][len(t) - 6:])
d = omdbg.Dbg(port, tok, 'e146')
c = omdbg.om.Client(port, tok)


def gui():
    s = c.status()
    if s.get('phase') != 'running':
        return 'PHASE %s %s' % (s.get('phase'), str(s.get('error'))[:200])
    return ((s.get('last') or {}).get('record') or {}).get('state_after') or '?'


def one(act, wait=1.0):
    c.key(act); time.sleep(wait); c.settle(max_s=4)


def set_table(rs):
    if not rs:
        d.write(TBLP, ((0).to_bytes(4, 'little') * 2).hex())
        return
    data = b''.join(int(v & 0xffff).to_bytes(2, 'little') for r in rs for v in r)
    d.write(TBL, data.hex())
    d.write(TBLP, ((TBL).to_bytes(4, 'little') + len(rs).to_bytes(4, 'little')).hex())


def snap():
    out = {}
    a = LO
    while a < HI:
        try:
            b = d.read(a, CH)
            out[a] = hashlib.md5(b).hexdigest() if isinstance(b, bytes) else None
        except Exception:
            out[a] = None
        a += CH
    return out


print('state: %s' % gui()[:50])
set_table([])
one('down'); one('up')
set_table([rect])
one('down'); one('up')          # same cursor state as the reference snapshots
a = snap()
one('up'); one('down')
b = snap()
ch = [x for x in a if a[x] != b[x]]
print('changed 64 KB blocks between two identical repaints (rect armed): %d' % len(ch), ' '.join('%08x' % x for x in ch[:12]))
set_table([])
one('up'); one('down')
c2 = snap()
ch2 = [x for x in b if b[x] != c2[x]]
print('changed blocks when the rect is disarmed: %d' % len(ch2), ' '.join('%08x' % x for x in ch2[:12]))
for x in ch2[:6]:
    bb, cc = d.read(x, CH), d.read(x, CH)
    trans = {}
    n = 0
    for i in range(CH):
        if bb[i] != cc[i]:
            n += 1
            trans[(cc[i], bb[i])] = trans.get((cc[i], bb[i]), 0) + 1
    print('  block %08x: %d bytes differ; (without rect -> with rect) %s' % (x, n, sorted(trans.items(), key=lambda kv: -kv[1])[:8]))
d.detach()
