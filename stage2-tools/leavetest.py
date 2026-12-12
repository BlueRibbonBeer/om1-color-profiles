"""stage 4: draw n rectangles on the Color Profile page, then leave the page; report the session phase after each step.
    python -I leavetest.py <port> <token> <nrects> <disarm:0|1> [leave key, default menu]
"""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'stage0-tools'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'cp2-tools'))
import omdbg

TBLP, TBL = 0x62c80000, 0x62c80010
port, tok = int(sys.argv[1]), sys.argv[2]
n, disarm = int(sys.argv[3]), int(sys.argv[4])
leave = sys.argv[5] if len(sys.argv) > 5 else 'menu'
d = omdbg.Dbg(port, tok, 'e146')
c = omdbg.om.Client(port, tok)


def gui():
    s = c.status()
    if s.get('phase') != 'running':
        return 'PHASE %s %s' % (s.get('phase'), str(s.get('error'))[:300])
    return ((s.get('last') or {}).get('record') or {}).get('state_after') or '?'


def one(act, wait=1.0):
    if act.startswith('key:'):
        c.key(act[4:]); time.sleep(wait)
    elif act.startswith('sub:'):
        c.dial('sub', int(act[4:])); time.sleep(1.0)
    c.settle(max_s=4)
    print('   after %-9s %s' % (act, gui()[:70]), flush=True)


def set_table(rs):
    if not rs:
        d.write(TBLP, ((0).to_bytes(4, 'little') * 2).hex())
        return
    data = b''.join(int(v & 0xffff).to_bytes(2, 'little') for r in rs for v in r)
    d.write(TBL, data.hex())
    d.write(TBLP, ((TBL).to_bytes(4, 'little') + len(rs).to_bytes(4, 'little')).hex())


if gui() == '?':
    c.power(1); time.sleep(9); one('key:menu', 2.5)
set_table([])
d.call(0x603e94bd, d0=0, d1=2, a0=111, a1=55, frame=(0xA0, 12))
time.sleep(1.5)
for _ in range(6):
    g = gui()
    if 'DIRECT_PICTUREMODE' in g or 'MENU_DTL_SCP' in g or 'SS_MENU/' in g or 'SS_REC/' in g:
        one('key:menu', 1.8)
    else:
        break
one('key:menu', 2.0); one('key:ok', 2.0)
one('key:down')
rects = [(130 + (k % 11) * 68, 10 + (k // 11) * 60, 50, 40, 0xff, (k % 34) + 1, 0xffff, 0, 0, 0xffff, 0xffff, 0) for k in range(n)]
set_table(rects)
one('key:up')
if disarm:
    set_table([])
    one('key:down')
one('key:' + leave)
one('key:' + leave)
one('key:menu')
one('key:menu')
set_table([])
d.detach()
