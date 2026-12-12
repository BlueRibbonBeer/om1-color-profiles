"""stage 4: full command records (108 bytes) queued by 0x61039659 during one repaint, read at a break on each call.
    MODE=55 python -I osdrec2.py <port> <token> "x1,y1,w,h,style,idx,colour,O+24,O+16,O+22;..." [maxhits]   (opens the page first)
"""
import os
import sys
import threading
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'stage0-tools'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'cp2-tools'))
import omdbg

TBLP, TBL = 0x62c80000, 0x62c80010
Q = 0x61039659
port, tok = int(sys.argv[1]), sys.argv[2]
spec = sys.argv[3]
MAXH = int(sys.argv[4]) if len(sys.argv) > 4 else 8
MODE = int(os.environ.get('MODE', '55'))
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


def open_page():
    if gui() == '?':
        c.power(1); time.sleep(9); one('key:menu', 2.5)
    set_table([])
    d.call(0x603e94bd, d0=0, d1=2, a0=111, a1=MODE, frame=(0xA0, 12))
    time.sleep(1.5)
    for _ in range(6):
        g = gui()
        if 'DIRECT_PICTUREMODE' in g or 'MENU_DTL_SCP' in g or 'SS_MENU/' in g or 'SS_REC/' in g:
            one('key:menu', 1.8)
        else:
            break
    one('key:menu', 2.0); one('key:ok', 2.0)
    print('page: %s' % gui()[:60])


def set_table(rs):
    if not rs:
        d.write(TBLP, ((0).to_bytes(4, 'little') * 2).hex())
        return
    data = b''.join(int(v & 0xffff).to_bytes(2, 'little') for r in rs for v in r)
    d.write(TBL, data.hex())
    d.write(TBLP, ((TBL).to_bytes(4, 'little') + len(rs).to_bytes(4, 'little')).hex())


rects = []
for m in spec.split(';'):
    if m:
        t = [int(v, 0) for v in m.split(',')]
        rects.append(tuple(t + [0xffff, 0, 0, 0xffff, 0xffff, 0][len(t) - 6:]))
open_page()
one('key:down'); one('key:up'); one('key:down'); one('key:up')
set_table(rects)
hits = []
th = threading.Thread(target=lambda: (omdbg.om.Client(port, tok).key('down')), daemon=True)
d.dbg({'op': 'break', 'pcs': [hex(Q)]})
th.start()
t0 = time.time()
while time.time() - t0 < 90 and len(hits) < MAXH:
    r = d.dbg({'op': 'cont', 'maxMs': 3000})
    if r and r.get('stop') == 'break':
        a0 = int(r['regs']['a0'], 16)
        rec = d.read(a0, 108)
        hits.append([int.from_bytes(rec[i:i + 4], 'little') for i in range(0, 108, 4)])
    else:
        st = d.dbg({'op': 'state'})
        if st.get('state') == 'halted':
            d.dbg({'op': 'resume'})
d.dbg({'op': 'break', 'pcs': []})
try:
    d.dbg({'op': 'resume'})
except Exception:
    pass
time.sleep(0.5)
try:
    c.settle(max_s=4)
except Exception:
    pass
for i, h in enumerate(hits):
    words = [w for w in h]
    last = max(k for k, w in enumerate(words) if w != 0)
    print('rec %2d: %s' % (i, ' '.join(('%08x' % w) if k <= last + 1 else '0' for k, w in enumerate(words))))
set_table([])
d.detach()
