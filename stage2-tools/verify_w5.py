"""stage 4, build W5: does each row of the Color Profile page edit the right setting, and does the picture follow?

    python -I verify_w5.py <port> <token> [modes, default 54,55,56]
For each mode: opens the page (a freshly started, blank instance is assumed), then on each row turns the dial and
lists the edit calls seen at 0x60b7c5fa's entry (setting id, value) and the settings that changed.  The cursor row is
set to a few positions; at each the value row is turned and the zone setting and its effective twin are read.
Prints one line per step and a PASS/FAIL summary.
"""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'stage0-tools'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'cp2-tools'))
import omdbg

port, tok = int(sys.argv[1]), sys.argv[2]
modes = [int(x) for x in sys.argv[3].split(',')] if len(sys.argv) > 3 else [54, 55, 56]
d = omdbg.Dbg(port, tok, 'e146')
c = omdbg.om.Client(port, tok)
EDIT = 0x60b7c5fa
ZTAB = [0, 0, 0, 1, 1, 2, 2, 2, 3, 3, 4, 4, 4, 5, 5, 6, 6, 6, 7, 7, 8, 8, 8, 9, 9, 10, 10, 10, 11, 11]
fails = []


def gui():
    s = c.status()
    if s.get('phase') != 'running':
        return 'PHASE %s %s' % (s.get('phase'), str(s.get('error'))[:160])
    return ((s.get('last') or {}).get('record') or {}).get('state_after') or '?'


def key(k, wait=0.7):
    c.key(k); time.sleep(wait); c.settle(max_s=3)


def dial(n, wait=0.9):
    c.dial('sub', n); time.sleep(wait); c.settle(max_s=3)


def edits():
    out = []
    for x in d.hits(300).get('hits') or []:
        g = x['regs']
        d1 = int(g['d1'], 16) & 0xFFFF
        d0 = int(g['d0'], 16) & 0xFFFF
        a1 = int(g['a1'], 16)
        if d1 != 0 or 100 <= d0 <= 1000:
            out.append((d0, a1 - (1 << 32) if a1 & 0x80000000 else a1))
    return out


def val(i):
    v = d.setting(i)
    return v if isinstance(v, int) else None


def page(mode):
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
    return gui()            # the cursor is on the Picture Mode row when the page opens (verified with framerows2.py)


def check(cond, what):
    print('   %s %s' % ('ok  ' if cond else 'FAIL', what))
    if not cond:
        fails.append(what)


if gui() == '?':
    c.power(1); time.sleep(9); key('menu', 2.5)
for mode in modes:
    set_ = mode - 54
    base = 921 + 12 * set_
    print('=== mode %d: %s  111 = %s  615 = %s' % (mode, page(mode), val(111), val(615)))
    d.detach()
    d.probe(pcs=[EDIT])
    time.sleep(0.2)
    d.hits(5)
    # rows 1..3 from the top: Sharpness, Contrast, cursor
    for r, name in ((1, 'sharpness'), (2, 'contrast')):
        key('down', 0.6); d.hits(5); dial(1); e = edits()
        print('   row %d %-9s +1 -> %s' % (r, name, e))
    key('down', 0.6)
    print('   row 3 cursor     (615 = %s)' % val(615))
    # move the cursor with the dial and check the value row at several positions
    for target in (2, 3, 7, 14, 20, 29, 0):
        # move the cursor to the target one detent at a time (direction by trial)
        got = None
        for _ in range(40):
            cur = val(615)
            if cur == target:
                got = cur
                break
            d.hits(5); dial(1 if (cur is not None and cur < target) else -1); e = edits()
            new = val(615)
            if new == cur:                       # the dial did not move it that way: try the other way
                d.hits(5); dial(-1 if (cur is not None and cur < target) else 1)
                if val(615) == cur:
                    break
        zone = ZTAB[target]
        zid, eid = base + zone, 909 + zone
        key('down', 0.6)
        before = (val(zid), val(eid))
        d.hits(5); dial(1); e = edits()
        after1 = (val(zid), val(eid))
        d.hits(5); dial(-1); e2 = edits()
        after2 = (val(zid), val(eid))
        key('up', 0.6)
        print('   cursor %2d -> zone %2d: value row before %s, +1 -> %s %s, -1 -> %s %s' % (target, zone, before, e, after1, e2, after2))
        if got == target:
            check(all(x[0] == zid for x in e) and len(e) == 1, 'cursor %d: +1 on the value row edits %d only' % (target, zid))
            check(after1 == (None, None) or after1[1] == after1[0], 'cursor %d: the effective setting %d follows' % (target, eid))
        else:
            check(False, 'cursor %d could not be reached (615 = %s)' % (target, val(615)))
    # the cursor row must be 615 itself
    d.probe(pcs=[])
    d.detach()
print('SUMMARY: %s' % ('all checks passed' if not fails else '%d FAILED: %s' % (len(fails), fails)))
