"""stage 2, build H2: do the values edited in the profiles' rows survive a power-off?

    python -I nvram_h2.py <port> <token> edit|check
The instance must run with a settings file (stage2-tools/wsl_nv.sh).
  edit : Color Profile 1: contrast +1, sharpness +1 (real dials on the page); Monochrome Profile 2: filter +1, sharpness +1; power off.
  check: (after a restart with the same file) prints what is stored.
"""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'stage0-tools'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'cp2-tools'))
import omdbg

port, tok, what = int(sys.argv[1]), sys.argv[2], sys.argv[3]
d = omdbg.Dbg(port, tok)
c = omdbg.om.Client(port, tok)
IDS = (111, 902, 967, 903, 906, 969, 982, 7, 8, 130, 131, 909)


def gui():
    s = c.status()
    if s.get('phase') != 'running':
        return 'PHASE %s %s' % (s.get('phase'), str(s.get('error'))[:160])
    return ((s.get('last') or {}).get('record') or {}).get('state_after') or '?'


def key(k, wait=0.7):
    c.key(k); time.sleep(wait); c.settle(max_s=3)


def vals():
    return {i: d.setting(i) for i in IDS}


def page(mode):
    d.call(0x603e94bd, d0=0, d1=2, a0=111, a1=mode, frame=(0xA0, 12))
    time.sleep(1.2)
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
    for _ in range(8):
        key('up', 0.3)
    return gui()


if what == 'edit':
    if gui() == '?':
        c.power(1); time.sleep(9)
    print('start', gui(), vals())
    print(page(54))
    for _ in range(3):
        key('down', 0.5)
    c.dial('sub', 1); time.sleep(1.0); c.settle(max_s=3)        # sharpness row: one detent
    print('after colour sharpness +1', vals())
    print(page(58))
    for _ in range(1):
        key('down', 0.5)
    c.dial('sub', 1); time.sleep(1.0); c.settle(max_s=3)        # filter row
    print('after mono filter +1', vals())
    print('power off'); c.power(0); time.sleep(8)
    print('state', gui())
else:
    c.power(1); time.sleep(10)
    print('after restart', gui(), vals())
    print('effective before any mode change:', {i: d.setting(i) for i in (7, 8, 130, 131)})
    if what == 'check-edit':
        # leave the profile for a stock mode and come back with the real dial: the picture follows again
        print(page(58))
        for _ in range(3):
            key('down', 0.5)                                  # the Picture Mode row
        c.dial('sub', 1); time.sleep(1.0); c.settle(max_s=3)   # to another mode
        c.dial('sub', -1); time.sleep(1.0); c.settle(max_s=3)  # back
        print('after leaving and coming back', vals())
        print(page(54))
        for _ in range(3):
            key('down', 0.5)                                  # sharpness row of {111, 7, 8}
        c.dial('sub', 1); time.sleep(1.0); c.settle(max_s=3)
        c.dial('sub', 1); time.sleep(1.0); c.settle(max_s=3)
        print('after colour sharpness +2', vals())
        print('power off'); c.power(0); time.sleep(8)
        print('state', gui())
