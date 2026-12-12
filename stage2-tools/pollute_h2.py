"""stage 2, build H2: do the profiles' row edits leave the stock modes' own settings alone?

    python -I pollute_h2.py <port> <token>          (a freshly started, blank instance)

Edits every row of Color Profile 1 and Monochrome Profile 1 (two detents each way), then compares every family
setting of the stock modes (117..129), their effective settings and the other sets with the values before.  Then it
walks the stock modes 0, 1, 2, 3 (each: mode change, one detent on the picture mode row is NOT turned) and prints what
each mode's refresh made of the effective settings, to show the picture follows the mode's own family again.
"""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'stage0-tools'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'cp2-tools'))
import omdbg

port, tok = int(sys.argv[1]), sys.argv[2]
d = omdbg.Dbg(port, tok)
c = omdbg.om.Client(port, tok)
FAMILY = [117, 118, 119, 120, 121, 122, 123, 124, 125, 126, 127, 128, 129]
EFF = [7, 8, 59, 105, 130, 131, 974, 984, 988, 382, 383, 690] + list(range(909, 921))
SETS = list(range(903, 909)) + list(range(968, 974)) + list(range(978, 984)) + list(range(921, 957)) + [902, 967]
WATCH = FAMILY + EFF + SETS + [111]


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


def page(mode):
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
    for _ in range(8):
        key('up', 0.3)
    return gui()


def rows(mode, n):
    """n rows from the top, two detents each way on each"""
    g = page(mode)
    print('mode %d: %s' % (mode, g))
    if 'DIRECT_PICTUREMODE' not in g:
        print('   NOT ON THE PAGE'); return
    for r in range(1, n + 1):
        key('down', 0.6)
        before = snap()
        c.dial('sub', 1); time.sleep(0.9); c.settle(max_s=3)
        c.dial('sub', 1); time.sleep(0.9); c.settle(max_s=3)
        c.dial('sub', -1); time.sleep(0.9); c.settle(max_s=3)
        after = snap()
        print('   row %d: %s' % (r, diff(before, after)))
        if 'DIRECT_PICTUREMODE' not in gui():
            print('   left the page'); return


if gui() == '?':
    c.power(1); time.sleep(9); key('menu', 2.5)
    # a fresh instance's first OK lands on the super control panel if the menu was left; get to the page once
    page(3)
start = snap()
print('before:', {k: v for k, v in start.items() if v})
rows(54, 3)                     # Picture Mode, Sharpness, Contrast (two of them are not the Picture Mode row)
rows(57, 5)
after = snap()
print('AFTER THE PROFILE EDITS -- settings that differ from before:')
ch = diff(start, after)
for k in sorted(ch):
    print('   %d: %s' % (k, ch[k]))
bad = [k for k in ch if k in FAMILY]
other = [k for k in ch if k in SETS and k not in (903, 904, 906, 907, 968, 969, 971, 972, 978, 979, 981, 982)]
print('family settings of the stock modes touched:', bad or 'none')
print('settings of other sets (2, 3) or the colour sectors touched:', other or 'none')
for mode in (0, 1, 2, 3):
    page(mode)
    now = snap()
    print('stock mode %d: effective %s' % (mode, {k: now[k] for k in (7, 8, 59, 105, 130, 131, 909, 910)}))
    fam = {k: now[k] for k in FAMILY}
    if fam != {k: start[k] for k in FAMILY}:
        print('   FAMILY DIFFERS FROM BEFORE:', {k: (start[k], fam[k]) for k in FAMILY if fam[k] != start[k]})
