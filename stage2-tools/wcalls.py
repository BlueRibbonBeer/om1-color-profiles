"""stage 4 (the real wheel): which GUI-side "various draw" calls the stock Color Creator wheel makes, in order, with
which registers, for each input.  Non-stopping probes (d.probe) on the c3d interface and its GUI callers.

    python -I wcalls.py <port> <token> <mode> "<act;act;...>"
A freshly started, blank instance is assumed.  Actions: key:name, sub:n, main:n, enter (leave and re-enter the page).
"""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'stage0-tools'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'cp2-tools'))
import omdbg

port, tok, mode = int(sys.argv[1]), sys.argv[2], int(sys.argv[3])
acts = sys.argv[4].split(';')
d = omdbg.Dbg(port, tok, 'e146')
c = omdbg.om.Client(port, tok)
F = {
    0x60b6ab6d: 'api_60b6ab6d', 0x60b6abd2: 'api_60b6abd2', 0x60b122dc: 'start_type', 0x60b11c59: 'start_layer',
    0x60424b14: 'ctr_start', 0x61048c2d: 'c3d_start', 0x61048cb9: 'c3d_post', 0x61048cfa: 'c3d_f8cfa', 0x61048d33: 'c3d_f8d33',
    0x61048dc5: 'c3d_f8dc5', 0x61048dd9: 'c3d_f8dd9', 0x60b12988: 'update_a', 0x60b12dd1: 'update_b', 0x60b131b8: 'after_start',
    0x60b1374b: 'after_2', 0x60ae1507: 'disp_a', 0x60424ecc: 'ctr_b', 0x60424e6e: 'ctr_update', 0x60b120b6: 'f_60b120b6',
    0x6104842e: 'lib_4842e', 0x610484e6: 'lib_484e6', 0x61048cdd: 'lib_48cdd', 0x61048d99: 'lib_48d99',
}
PCS = sorted(F)


def gui():
    s = c.status()
    if s.get('phase') != 'running':
        return 'PHASE %s %s' % (s.get('phase'), str(s.get('error'))[:200])
    return ((s.get('last') or {}).get('record') or {}).get('state_after') or '?'


def one(act, wait=1.2):
    if act == 'enter':
        for _ in range(4):
            for _ in range(6):
                g = gui()
                if 'DIRECT_PICTUREMODE' in g or 'MENU_DTL_SCP' in g or 'SS_MENU/' in g or 'SS_REC/' in g:
                    one('key:menu', 1.8)
                else:
                    break
            one('key:menu', 2.0)
            one('key:ok', 2.0)
            if 'DIRECT_PICTUREMODE' in gui():
                break
        return
    if act.startswith('key:'):
        c.key(act[4:]); time.sleep(wait)
    elif act.startswith('sub:'):
        c.dial('sub', int(act[4:])); time.sleep(1.2)
    elif act.startswith('main:'):
        c.dial('main', int(act[5:])); time.sleep(1.2)
    c.settle(max_s=4)


def fmt(h):
    g = h['regs']
    r = lambda k: int(g[k], 16) & 0xFFFFFFFF
    pc = int(h['pc'], 16) if isinstance(h.get('pc'), str) and h.get('pc') else (h.get('pc') or 0)
    name = F.get(pc, '0x%08x' % pc)
    return '%-14s d0=%-10s d1=%-10s d2=%-10s d3=%-10s a0=%-10s a1=%-10s a2=%-10s a3=%s' % (
        name, r('d0'), r('d1'), r('d2'), r('d3'), r('a0'), r('a1'), r('a2'), r('a3'))


if gui() == '?':
    c.power(1); time.sleep(9); one('key:menu', 2.5)
d.call(0x603e94bd, d0=0, d1=2, a0=111, a1=mode, frame=(0xA0, 12))
time.sleep(1.5)
# get to the live view first so that the page entry itself can be watched
for _ in range(6):
    g = gui()
    if 'DIRECT_PICTUREMODE' in g or 'MENU_DTL_SCP' in g or 'SS_MENU/' in g or 'SS_REC/' in g:
        one('key:menu', 1.8)
    else:
        break
print('before the page: %s  111 = %s' % (gui()[:60], d.setting(111)), flush=True)
d.probe(pcs=PCS)
time.sleep(0.3)
d.hits(5)
for a in acts:
    one(a)
    hs = d.hits(400).get('hits') or []
    print('--- %s  (%d calls)  %s' % (a, len(hs), gui()[:44]), flush=True)
    for h in hs[:60]:
        print('     ' + fmt(h), flush=True)
    if len(hs) > 60:
        print('     ... %d more' % (len(hs) - 60), flush=True)
d.probe(pcs=[])
d.detach()
