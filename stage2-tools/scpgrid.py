"""stage 2: walk the super control panel with RIGHT / DOWN and dial one detent on every cell; print the cell's edited
setting id (the kind-2 hits at 0x60b7c5fa's entry) so the sharpness / contrast cells can be found.

    python -I scpgrid.py <port> <token> <picture mode value> [rows] [cols]
"""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'stage0-tools'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'cp2-tools'))
import omdbg

port, tok, mode = int(sys.argv[1]), sys.argv[2], int(sys.argv[3])
rows = int(sys.argv[4]) if len(sys.argv) > 4 else 4
cols = int(sys.argv[5]) if len(sys.argv) > 5 else 6
d = omdbg.Dbg(port, tok)
c = omdbg.om.Client(port, tok)
WATCH = [111, 902, 967, 7, 8, 59, 105, 130, 131] + list(range(118, 130)) + list(range(903, 909)) + [968, 969, 970, 971, 972, 973, 978, 979, 980, 981, 982, 983]


def gui():
    s = c.status()
    if s.get('phase') != 'running':
        return 'PHASE %s %s' % (s.get('phase'), str(s.get('error'))[:120])
    return ((s.get('last') or {}).get('record') or {}).get('state_after') or '?'


def snap():
    return {i: d.setting(i) for i in WATCH}


def key(k, wait=0.9):
    c.key(k); time.sleep(wait); c.settle(max_s=3)


if gui() == '?':
    c.power(1); time.sleep(9)
    key('menu', 2.5)
print('start', gui())
d.call(0x603e94bd, d0=0, d1=2, a0=111, a1=mode, frame=(0xA0, 12))
time.sleep(1.5)
for _ in range(6):
    g = gui()
    if 'DIRECT_PICTUREMODE' in g or 'MENU_DTL_SCP' in g or 'SS_MENU/' in g or 'SS_REC/' in g:
        key('menu', 2.2)
    else:
        break
key('ok', 1.6)
print('panel', gui(), ' 111 =', d.setting(111), ' 902 =', d.setting(902), ' 967 =', d.setting(967))
if 'MENU_DTL_SCP' not in gui():
    raise SystemExit('not on the super control panel')
d.detach()
d.probe(pcs=[0x60b7c5fa])
time.sleep(0.2)
d.hits(5)
prev = snap()
for r in range(rows):
    for col in range(cols):
        c.dial('sub', 1); time.sleep(0.9); c.settle(max_s=3)
        hits = d.hits(400).get('hits') or []
        edits = sorted({int(x['regs']['d0'], 16) & 0xFFFF for x in hits if (int(x['regs']['d1'], 16) & 0xFFFF) != 0})
        allids = sorted({int(x['regs']['d0'], 16) & 0xFFFF for x in hits})
        now = snap()
        ch = {k: (prev[k], now[k]) for k in WATCH if isinstance(now[k], int) and isinstance(prev[k], int) and now[k] != prev[k]}
        print('r%d c%d: edits %s  all %s  changed %s' % (r, col, edits, allids[:6], ch))
        prev = now
        if 'MENU_DTL_SCP' not in gui():
            print('left the panel:', gui()); break
        key('right')
    else:
        key('down')
        continue
    break
d.probe(pcs=[])
print('done', gui(), ' 111 =', d.setting(111))
