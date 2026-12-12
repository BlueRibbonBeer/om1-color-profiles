"""stage 2: for one picture mode, walk the rows of the picture mode page and tell for each row which setting a dial
(+1) edits and which way the value moves.  A freshly started, blank instance is assumed.

    python -I rowmap.py <port> <token> <mode> [rows]
Prints one line per row: the edit calls seen at 0x60b7c5fa's entry (setting id, the value written) for +1 and for -1.
"""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'stage0-tools'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'cp2-tools'))
import omdbg

port, tok, mode = int(sys.argv[1]), sys.argv[2], int(sys.argv[3])
rows = int(sys.argv[4]) if len(sys.argv) > 4 else 6
d = omdbg.Dbg(port, tok)
c = omdbg.om.Client(port, tok)
EDIT = 0x60b7c5fa


def gui():
    s = c.status()
    if s.get('phase') != 'running':
        return 'PHASE %s %s' % (s.get('phase'), str(s.get('error'))[:160])
    return ((s.get('last') or {}).get('record') or {}).get('state_after') or '?'


def key(k, wait=0.7):
    c.key(k); time.sleep(wait); c.settle(max_s=3)


def edits():
    h = d.hits(300).get('hits') or []
    out = []
    for x in h:
        g = x['regs']
        d1 = int(g['d1'], 16) & 0xFFFF
        d0 = int(g['d0'], 16) & 0xFFFF
        a1 = int(g['a1'], 16)
        if d1 != 0 or 100 <= d0 <= 1000:
            out.append((d0, d1, a1 - (1 << 32) if a1 & 0x80000000 else a1))
    return out


if gui() == '?':
    c.power(1); time.sleep(9); key('menu', 2.5)
d.call(0x603e94bd, d0=0, d1=2, a0=111, a1=mode, frame=(0xA0, 12))
time.sleep(1.5)
for _ in range(4):
    for _ in range(6):
        g = gui()
        if 'DIRECT_PICTUREMODE' in g or 'MENU_DTL_SCP' in g or 'SS_MENU/' in g or 'SS_REC/' in g:
            key('menu', 1.8)
        else:
            break
    key('menu', 2.0)
    key('ok', 2.0)
    if 'DIRECT_PICTUREMODE' in gui():
        break
print('mode %d: %s  111 = %s' % (mode, gui(), d.setting(111)))
d.detach()
d.probe(pcs=[EDIT])
time.sleep(0.2)
d.hits(5)
for r in range(1, rows + 1):
    key('down', 0.6)
    d.hits(5)
    c.dial('sub', 1); time.sleep(0.9); c.settle(max_s=3)
    plus = edits()
    c.dial('sub', -1); time.sleep(0.9); c.settle(max_s=3)
    minus = edits()
    if 'DIRECT_PICTUREMODE' not in gui():
        print('row %d: left the page (%s)' % (r, gui())); break
    print('row %d:  +1 -> %s   -1 -> %s' % (r, plus, minus))
d.probe(pcs=[])
