"""stage 4: one rectangle given on the command line on the Color Profile page; reports engine FILL errors of that
repaint, the session phase after the repaint and after leaving the page with the table disarmed first.
    python -I boundtest.py <port> <token> "x,y,w,h,colour"
"""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'stage0-tools'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'cp2-tools'))
import omdbg

TBLP, TBL = 0x62c80000, 0x62c80010
DEBUG, EXEC_LOG, EXEC_SLOTS, WIN = 0x8E000000, 0x1000, 256, 0x5000
port, tok = int(sys.argv[1]), sys.argv[2]
t = [int(v, 0) for v in sys.argv[3].split(',')]
rect = tuple(t + [0xff, 1, 0xffff, 0, 0, 0xffff, 0xffff, 0][len(t) - 4:])
d = omdbg.Dbg(port, tok, 'e146')
c = omdbg.om.Client(port, tok)


def gui():
    s = c.status()
    if s.get('phase') != 'running':
        return 'PHASE %s %s' % (s.get('phase'), str(s.get('error'))[:500])
    return ((s.get('last') or {}).get('record') or {}).get('state_after') or '?'


def one(act, wait=1.0):
    if act.startswith('key:'):
        c.key(act[4:]); time.sleep(wait)
    c.settle(max_s=4)
    return gui()


def set_table(rs):
    if not rs:
        d.write(TBLP, ((0).to_bytes(4, 'little') * 2).hex())
        return
    data = b''.join(int(v & 0xffff).to_bytes(2, 'little') for r in rs for v in r)
    d.write(TBL, data.hex())
    d.write(TBLP, ((TBL).to_bytes(4, 'little') + len(rs).to_bytes(4, 'little')).hex())


def window():
    b = d.read(DEBUG, WIN)
    w = [int.from_bytes(b[i:i + 4], 'little') for i in range(0, 0x40, 4)]
    return b, w


def ushr(v, n):
    return (v & 0xffffffff) >> n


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
one('key:down'); one('key:up')
set_table([rect])
b, w = window(); e0 = w[2]; t0 = w[10]
g1 = one('key:down')
b, w = window(); e1 = w[2]; t1 = w[10]
fills = []
for tt in range(t0, t1):
    o = EXEC_LOG + (tt % EXEC_SLOTS) * 64
    rec = [int.from_bytes(b[o + 4 * i:o + 4 * i + 4], 'little') for i in range(16)]
    if rec[2] >= 4 and (rec[4] & 0xff) == 0x10:
        dd, w0, a = rec[7], rec[4], rec[6]
        wd = ((ushr(dd, 11) & 0x7FF) | (ushr(w0, 17) & 1) << 11) + 1
        ht = ((dd & 0x7FF) | (ushr(w0, 16) & 1) << 11) + 1
        fills.append('color=%d dst=%08x w=%d h=%d%s' % (rec[5], ((ushr(w0, 24) & 7) << 29) | ushr(a, 3), wd, ht, '' if rec[3] == 0 else ' ERROR=%d' % rec[3]))
set_table([])
g2 = one('key:up')
g3 = one('key:menu'); g4 = one('key:menu'); g5 = one('key:menu')
print('rect %s: engine errors %d -> %d; fills not colour-31: %s' % (rect[:6], e0, e1, ' | '.join(f for f in fills if 'color=31' not in f)[:300]))
print('after draw: %s' % g1[:60])
print('after disarm+up: %s' % g2[:60])
print('after leave (menu x3): %s | %s | %s' % (g3[:60], g4[:60], g5[:60]))
d.detach()
