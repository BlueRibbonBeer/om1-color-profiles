"""stage 4 (CPU wheel): break at pc(s) (run-time), on each hit print the registers and N stack words from sp, continue.
    python -I pbrk.py <port> <token> <mode> "<act;act;...>" <words> <pc> [<pc> ...]      (env MAXHITS, default 6)
A freshly started, blank instance is assumed; the page of <mode> is opened first.
"""
import os
import sys
import threading
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'stage0-tools'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'cp2-tools'))
import fwidx
import omdbg

port, tok, mode = int(sys.argv[1]), sys.argv[2], int(sys.argv[3])
acts = sys.argv[4].split(';')
words = int(sys.argv[5])
PCS = [int(x, 0) for x in sys.argv[6:]]
MAXHITS = int(os.environ.get('MAXHITS', '6'))
d = omdbg.Dbg(port, tok, 'e146')
c = omdbg.om.Client(port, tok)
im = fwidx.Img('e146')
LO, HI = fwidx.BASE, fwidx.BASE + len(im.img)


def gui():
    s = c.status()
    if s.get('phase') != 'running':
        return 'PHASE %s %s' % (s.get('phase'), str(s.get('error'))[:200])
    return ((s.get('last') or {}).get('record') or {}).get('state_after') or '?'


def one(act, wait=1.2):
    if act.startswith('key:'):
        c.key(act[4:]); time.sleep(wait)
    elif act.startswith('sub:'):
        c.dial('sub', int(act[4:])); time.sleep(1.2)
    elif act.startswith('main:'):
        c.dial('main', int(act[5:])); time.sleep(1.2)
    c.settle(max_s=4)


if gui() == '?':
    c.power(1); time.sleep(9); one('key:menu', 2.5)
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
hits = [0]
done = threading.Event()


def drive():
    cc = omdbg.om.Client(port, tok)
    for a in acts:
        if done.is_set():
            break
        if a.startswith('key:'):
            cc.key(a[4:]); time.sleep(1.2)
        elif a.startswith('sub:'):
            cc.dial('sub', int(a[4:])); time.sleep(1.2)
        elif a.startswith('main:'):
            cc.dial('main', int(a[5:])); time.sleep(1.2)


d.dbg({'op': 'break', 'pcs': [hex(p) for p in PCS]})
th = threading.Thread(target=drive, daemon=True)
th.start()
t0 = time.time()
while time.time() - t0 < 120 and hits[0] < MAXHITS and not done.is_set():
    r = d.dbg({'op': 'cont', 'maxMs': 3000})
    if r and r.get('stop') == 'break':
        hits[0] += 1
        g = r['regs']
        pc = int(g['pc'], 16)
        sp = int(g['sp'], 16)
        print('--- hit %d at %08x  d0=%08x d1=%08x d2=%08x d3=%08x a0=%08x a1=%08x a2=%08x a3=%08x sp=%08x' % (
            hits[0], pc, *(int(g[k], 16) & 0xffffffff for k in ('d0', 'd1', 'd2', 'd3', 'a0', 'a1', 'a2', 'a3')), sp), flush=True)
        st = d.u32s(sp, words)
        for i in range(0, len(st), 8):
            row = ''
            for j, w in enumerate(st[i:i + 8]):
                w &= 0xffffffff
                e = im.entry(w) if LO <= w < HI else None
                row += ' %3d:%08x%s' % (i + j, w, ('<%x+%x>' % (e, w - e)) if e and w != e else ('<%x>' % e if e else ''))
            print('   ' + row, flush=True)
        if hits[0] >= MAXHITS:
            break
    else:
        st = d.dbg({'op': 'state'})
        if st.get('state') == 'halted':
            d.dbg({'op': 'resume'})
done.set()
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
print('after: %s' % gui()[:60])
d.detach()
