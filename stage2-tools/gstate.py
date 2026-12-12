"""the GUI state through the firmware's caller word: *(0x603679cc) -> two bytes (super, sub).   python -I gstate.py <port> <token>"""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'stage0-tools'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'cp2-tools'))
import omdbg

port, tok = int(sys.argv[1]), sys.argv[2]
d = omdbg.Dbg(port, tok, 'e146')
c = omdbg.om.Client(port, tok)


def st():
    gc = d.u32s(0x603679cc, 1)[0]
    if not gc:
        return gc, None
    b = d.read(gc, 4)
    return gc, '%02x %02x %02x %02x' % tuple(b)


def gui():
    s = c.status()
    return 'PHASE %s' % s.get('phase') if s.get('phase') != 'running' else ((s.get('last') or {}).get('record') or {}).get('state_after') or '?'


for act in sys.argv[3:]:
    if act.startswith('key:'):
        c.key(act[4:]); time.sleep(1.2); c.settle(max_s=4)
    print('%-12s %s   caller %08x state bytes %s' % (act, gui()[:50], *st()))
print('%-12s %s   caller %08x state bytes %s' % ('(end)', gui()[:50], *st()))
d.detach()
