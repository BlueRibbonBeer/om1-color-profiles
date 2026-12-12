"""the GUI state string (and the firmware caller word's bytes) on the picture-mode page of each mode given.
    python -I stateof.py <port> <token> <mode> [<mode> ...]
"""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'stage0-tools'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'cp2-tools'))
import omdbg

port, tok = int(sys.argv[1]), sys.argv[2]
modes = [int(x) for x in sys.argv[3:]]
d = omdbg.Dbg(port, tok, 'e146')
c = omdbg.om.Client(port, tok)


def gui():
    s = c.status()
    if s.get('phase') != 'running':
        return 'PHASE %s %s' % (s.get('phase'), str(s.get('error'))[:300])
    return ((s.get('last') or {}).get('record') or {}).get('state_after') or '?'


def one(act, wait=1.2):
    if act.startswith('key:'):
        c.key(act[4:]); time.sleep(wait)
    c.settle(max_s=4)


def word():
    r = d.dbg({'op': 'read', 'addr': hex(0x603679cc), 'size': 4})
    if not r.get('ok'):
        return 'unreadable'
    gc = int.from_bytes(bytes.fromhex(r['hex']), 'little')
    if not gc:
        return 'caller 0'
    b = d.read(gc, 4)
    return 'caller %08x bytes %s' % (gc, b.hex(' ') if isinstance(b, bytes) else str(b))


if gui() == '?':
    c.power(1); time.sleep(9); one('key:menu', 2.5)
for m in modes:
    d.call(0x603e94bd, d0=0, d1=2, a0=111, a1=m, frame=(0xA0, 12))
    time.sleep(1.5)
    for _ in range(6):
        g = gui()
        if 'DIRECT_PICTUREMODE' in g or 'MENU_DTL_SCP' in g or 'SS_MENU/' in g or 'SS_REC/' in g:
            one('key:menu', 1.8)
        else:
            break
    print('mode %2d live view : %-52s %s' % (m, gui()[:52], word()))
    one('key:menu', 2.0); one('key:ok', 2.0)
    print('mode %2d page      : %-52s %s' % (m, gui()[:52], word()))
    one('key:down')
    print('mode %2d page+down : %-52s %s' % (m, gui()[:52], word()))
d.detach()
