"""stage 2: get the camera onto the picture mode page in a given picture mode with the cursor on row <down>, and print
the state.  Then the caller can run cp2-tools/exec_trace.py for one dial.

    python -I topage.py <port> <token> <picture mode value> <down>
"""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'stage0-tools'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'cp2-tools'))
import omdbg

port, tok, mode, down = int(sys.argv[1]), sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
d = omdbg.Dbg(port, tok)
c = omdbg.om.Client(port, tok)


def gui():
    s = c.status()
    if s.get('phase') != 'running':
        return 'PHASE %s %s' % (s.get('phase'), str(s.get('error'))[:120])
    return ((s.get('last') or {}).get('record') or {}).get('state_after') or '?'


def key(k, wait=1.0):
    c.key(k); time.sleep(wait); c.settle(max_s=4)


if gui() == '?':
    c.power(1); time.sleep(9); key('menu', 2.5)
d.call(0x603e94bd, d0=0, d1=2, a0=111, a1=mode, frame=(0xA0, 12))
time.sleep(1.5)
for _ in range(6):
    g = gui()
    if 'DIRECT_PICTUREMODE' in g or 'MENU_DTL_SCP' in g or 'SS_MENU/' in g or 'SS_REC/' in g:
        key('menu', 2.2)
    else:
        break
key('menu', 2.2)
key('ok', 2.2)
if 'DIRECT_PICTUREMODE' not in gui():
    raise SystemExit('could not open the picture mode page: %s' % gui())
for _ in range(down):
    key('down', 0.9)
print('page %s  111 = %d  902 = %d  967 = %d  7 = %d  8 = %d  130 = %d  131 = %d' % (
    gui(), d.setting(111), d.setting(902), d.setting(967), d.setting(7), d.setting(8), d.setting(130), d.setting(131)))
