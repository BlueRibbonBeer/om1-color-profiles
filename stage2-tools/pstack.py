"""stage 4 (CPU wheel): raw stack words (and registers) at the entry of a function during a page repaint.
    python -I pstack.py <port> <token> <mode> "<act;act;...>" <words> <pc> [<pc> ...]
"""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'stage0-tools'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'cp2-tools'))
import fwidx
import omdbg

port, tok, mode = int(sys.argv[1]), sys.argv[2], int(sys.argv[3])
acts = sys.argv[4].split(';')
words = int(sys.argv[5])
PCS = [int(x, 0) for x in sys.argv[6:]]
d = omdbg.Dbg(port, tok, 'e146')
c = omdbg.om.Client(port, tok)
im = fwidx.Img('e146')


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
d.probe(pcs=PCS, stack=[[hex(p), words] for p in PCS])
time.sleep(0.3)
d.hits(5)
shown = set()
for a in acts:
    one(a)
    hs = d.hits(3000).get('hits') or []
    for h in hs:
        pch = int(h['pc'], 16) + 0x10021020
        if pch in shown and os.environ.get('ALL') != '1':
            continue
        shown.add(pch)
        g = h['regs']
        print('--- %x  d0=%s d1=%s d2=%s d3=%s a0=%s a1=%s a2=%s a3=%s sp=%s' % (
            pch, g['d0'], g['d1'], g['d2'], g['d3'], g['a0'], g['a1'], g['a2'], g['a3'], g['sp']), flush=True)
        st = [int(x, 16) if isinstance(x, str) else x for x in (h.get('stack') or [])]
        for i in range(0, len(st), 8):
            row = ''
            for j, w in enumerate(st[i:i + 8]):
                e = im.entry(w) if fwidx.BASE <= w < fwidx.BASE + len(im.img) else None
                row += ' %3d:%08x%s' % (i + j, w & 0xffffffff, ('<%x+%x>' % (e, w - e)) if e and w != e else ('<%x>' % e if e else ''))
            print('   ' + row, flush=True)
d.probe(pcs=[])
d.detach()
