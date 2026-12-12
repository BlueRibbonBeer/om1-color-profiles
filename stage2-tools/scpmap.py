"""stage 2: what setting id does the super control panel hand to the row function on each of its cells, in one picture
mode.  One detent per cell, then RIGHT.  Prints, per cell, the ids seen at 0x60b7c5fa's entry (d0) and the settings
that changed.  Read-only towards the firmware image; it does change the camera's settings in this (blank) session.

    python -I scpmap.py <port> <token> <picture mode value> [cells]
"""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'stage0-tools'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'cp2-tools'))
import omdbg

port, tok, mode = int(sys.argv[1]), sys.argv[2], int(sys.argv[3])
cells = int(sys.argv[4]) if len(sys.argv) > 4 else 12
d = omdbg.Dbg(port, tok)
c = omdbg.om.Client(port, tok)
IDS = [111, 902, 967, 7, 8, 59, 105, 130, 131] + list(range(118, 130)) + list(range(903, 909)) + [968, 969, 970, 971, 972, 973, 978, 979, 980, 981, 982, 983]


def gui():
    s = c.status()
    if s.get('phase') != 'running':
        return 'PHASE %s %s' % (s.get('phase'), str(s.get('error'))[:120])
    return ((s.get('last') or {}).get('record') or {}).get('state_after') or '?'


def snap():
    out = {}
    for i in IDS:
        v = d.setting(i)
        out[i] = v if isinstance(v, int) else None
    return out


s = c.status()
if (s.get('last') or {}).get('input') is None:
    c.power(1)
    time.sleep(9)
print('start', gui())
if gui() == '?':                       # a fresh instance sits on the menu's Picture Mode row and has no input record yet
    c.key('menu'); time.sleep(2.5); c.settle()
    print('after leaving the start menu', gui())
d.call(0x603e94bd, d0=0, d1=2, a0=111, a1=mode, frame=(0xA0, 12))
time.sleep(1.5)
print('mode set: 111 =', d.setting(111), ' 902 =', d.setting(902), ' 967 =', d.setting(967))
for _ in range(6):
    g = gui()
    if 'DIRECT_PICTUREMODE' in g or 'MENU_DTL_SCP' in g or 'SS_MENU/' in g or 'SS_REC/' in g:
        c.key('menu'); time.sleep(2.2); c.settle()
    else:
        break
print('shooting screen', gui())
c.key('ok'); time.sleep(1.6); c.settle(max_s=4)
print('panel', gui())
if 'MENU_DTL_SCP' not in gui():
    raise SystemExit('not on the super control panel')
d.detach()
d.probe(pcs=[0x60b7c5fa])
time.sleep(0.2)
d.hits(5)
prev = snap()
for i in range(cells):
    c.dial('sub', 1); time.sleep(1.1); c.settle(max_s=4)
    hits = d.hits(400).get('hits') or []
    seen = sorted({(int(x['regs']['d0'], 16) & 0xFFFF, int(x['regs']['d1'], 16) & 0xFFFF, int(x['regs']['a1'], 16) & 0xFFFF) for x in hits})
    now = snap()
    ch = {k: (prev[k], now[k]) for k in IDS if isinstance(now[k], int) and isinstance(prev[k], int) and now[k] != prev[k]}
    print('cell %2d: ids %s  changed %s  %s' % (i, seen[:8], ch, '' if gui() == '0x0403 SS_MENU_LV/ID_ST_MENU_DTL_SCP' else gui()))
    prev = now
    if 'MENU_DTL_SCP' not in gui():
        break
    c.key('right'); time.sleep(0.9); c.settle(max_s=3)
d.probe(pcs=[])
print('done; 111 =', d.setting(111))
