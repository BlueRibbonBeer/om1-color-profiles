"""stage 4: open the page, then compare OSD memory (0xB7000000..0xB8000000, 256 KB blocks) between a repaint with the
probe's table armed and one without; report changed blocks and, for the first ones, where the bytes lie (rows/cols).
    python -I osdscan2.py <port> <token> <mode> "x1,y1,w,h,style,idx,colour,O+24,O+16,O+22"
"""
import hashlib
import io
import os
import sys
import time

from PIL import Image

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'stage0-tools'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'cp2-tools'))
import omdbg

TBLP, TBL = 0x62c80000, 0x62c80010
port, tok, mode = int(sys.argv[1]), sys.argv[2], int(sys.argv[3])
t = [int(v, 0) for v in sys.argv[4].split(',')]
rect = tuple(t + [0xffff, 0, 0, 0xffff, 0xffff, 0][len(t) - 6:])
d = omdbg.Dbg(port, tok, 'e146')
c = omdbg.om.Client(port, tok)


def gui():
    s = c.status()
    if s.get('phase') != 'running':
        return 'PHASE %s %s' % (s.get('phase'), str(s.get('error'))[:200])
    return ((s.get('last') or {}).get('record') or {}).get('state_after') or '?'


def one(act, wait=1.0):
    if act.startswith('key:'):
        c.key(act[4:]); time.sleep(wait)
    elif act.startswith('sub:'):
        c.dial('sub', int(act[4:])); time.sleep(1.0)
    c.settle(max_s=4)


def set_table(rs):
    if not rs:
        d.write(TBLP, ((0).to_bytes(4, 'little') * 2).hex())
        return
    data = b''.join(int(v & 0xffff).to_bytes(2, 'little') for r in rs for v in r)
    d.write(TBL, data.hex())
    d.write(TBLP, ((TBL).to_bytes(4, 'little') + len(rs).to_bytes(4, 'little')).hex())


def blocks(lo=0xB7000000, hi=0xB8000000, ch=0x40000):
    out = {}
    a = lo
    while a < hi:
        b = d.read(a, ch)
        out[a] = b if isinstance(b, bytes) else None
        a += ch
    return out


if gui() == '?':
    c.power(1); time.sleep(9); one('key:menu', 2.5)
set_table([])
d.call(0x603e94bd, d0=0, d1=2, a0=111, a1=mode, frame=(0xA0, 12))
time.sleep(1.5)
for _ in range(6):
    g = gui()
    if 'DIRECT_PICTUREMODE' in g or 'MENU_DTL_SCP' in g or 'SS_MENU/' in g or 'SS_REC/' in g:
        one('key:menu', 1.8)
    else:
        break
one('key:menu', 2.0); one('key:ok', 2.0)
print('page: %s' % gui()[:60], flush=True)
one('key:down'); one('key:up')
set_table([rect]); one('key:down')
png = c.frame()
Image.open(io.BytesIO(png)).convert('RGB').save(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'stage2-out', 'frames-cpu', 'scan-armed.png'))
a = blocks()
set_table([]); one('key:up'); one('key:down')
png = c.frame()
Image.open(io.BytesIO(png)).convert('RGB').save(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'stage2-out', 'frames-cpu', 'scan-disarmed.png'))
b = blocks()
ch = [x for x in a if a[x] != b[x]]
print('armed -> disarmed: %d changed blocks: %s' % (len(ch), ' '.join('%08x' % x for x in ch[:16])))
for x in ch[:8]:
    xs = [i for i in range(len(a[x])) if a[x][i] != b[x][i]]
    rows = {}
    for i in xs:
        yy, xx = divmod(x + i, 1664)
        rows.setdefault(yy % 1200, []).append(xx)
    ys = sorted(rows)
    trans = {}
    for i in xs:
        trans[(b[x][i], a[x][i])] = trans.get((b[x][i], a[x][i]), 0) + 1
    print('  block %08x: %d bytes; (disarmed -> armed) %s' % (x, len(xs), sorted(trans.items(), key=lambda kv: -kv[1])[:6]))
    print('     first/last rows (y mod 1200): %s' % ', '.join('%d:%d..%d' % (y, min(rows[y]), max(rows[y])) for y in ys[:2] + ys[-2:]))
set_table([])
d.detach()
