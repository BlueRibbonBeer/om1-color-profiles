"""stage 2, build H1: does every profile row edit the CURRENT SET's setting, does the effective setting follow, and do
the stock modes behave as before?  Runs on the simulator instance (blank camera), one picture mode at a time.

    python -I verify_h1.py <port> <token> [modes: 57,58,54,56,3,0,1]
For each mode: open the picture mode page, put the cursor on each row in turn, dial one detent each way, and print
which settings changed (the set's setting, the effective one) and how many refreshes (0x603f60a8) each detent ran.
"""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'stage0-tools'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'cp2-tools'))
import omdbg

port, tok = int(sys.argv[1]), sys.argv[2]
modes = [int(x) for x in (sys.argv[3].split(',') if len(sys.argv) > 3 else ['57', '58', '54', '56', '3', '0', '1'])]
d = omdbg.Dbg(port, tok)
c = omdbg.om.Client(port, tok)
WATCH = [111, 902, 967, 7, 8, 59, 105, 130, 131, 117, 118, 120, 121, 123, 124, 126, 127, 128, 129] + \
        list(range(903, 909)) + list(range(968, 974)) + list(range(978, 984))
REFRESH = 0x603f60a8


def gui():
    s = c.status()
    if s.get('phase') != 'running':
        return 'PHASE %s %s' % (s.get('phase'), str(s.get('error'))[:160])
    return ((s.get('last') or {}).get('record') or {}).get('state_after') or '?'


def key(k, wait=0.7):
    c.key(k); time.sleep(wait); c.settle(max_s=3)


def snap():
    out = {}
    for i in WATCH:
        v = d.setting(i)
        out[i] = v if isinstance(v, int) else None
    return out


def diff(a, b):
    return {k: (a[k], b[k]) for k in WATCH if isinstance(a[k], int) and isinstance(b[k], int) and a[k] != b[k]}


def open_page(mode):
    d.call(0x603e94bd, d0=0, d1=2, a0=111, a1=mode, frame=(0xA0, 12))
    time.sleep(1.2)
    for _ in range(6):
        g = gui()
        if 'DIRECT_PICTUREMODE' in g or 'MENU_DTL_SCP' in g or 'SS_MENU/' in g or 'SS_REC/' in g:
            key('menu', 1.8)
        else:
            break
    key('menu', 1.8)
    key('ok', 1.8)
    return gui()


if gui() == '?':
    c.power(1); time.sleep(9); key('menu', 2.5)
fails = []
for mode in modes:
    g = open_page(mode)
    got = d.setting(111)
    print('=== mode %d: page %s  111 = %d  902 = %d  967 = %d' % (mode, g, got, d.setting(902), d.setting(967)))
    if 'DIRECT_PICTUREMODE' not in g or got != mode:
        fails.append('mode %d: page not opened (%s, 111 = %s)' % (mode, g, got)); continue
    for _ in range(8):
        key('up', 0.35)
    for row in range(1, 6):
        key('down', 0.6)
        before = snap()
        d.detach(); d.probe(pcs=[REFRESH]); time.sleep(0.1); d.hits(5)
        c.dial('sub', 1); time.sleep(0.9); c.settle(max_s=3)
        n1 = len(d.hits(400).get('hits') or [])
        mid = snap()
        c.dial('sub', -1); time.sleep(0.9); c.settle(max_s=3)
        n2 = len(d.hits(400).get('hits') or [])
        after = snap()
        d.probe(pcs=[])
        if gui() != '0x0418 SS_MENU_LV/ID_ST_DIRECT_PICTUREMODE_ART':
            print('   row %d: LEFT THE PAGE: %s' % (row, gui())); fails.append('mode %d row %d left the page' % (mode, row)); break
        print('   row %d: +1 -> %s  (refreshes %d)   -1 -> %s  (refreshes %d)' % (row, diff(before, mid), n1, diff(mid, after), n2))
print('RESULT:', 'no failure recorded' if not fails else fails)
