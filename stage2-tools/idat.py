"""stage 2: on the picture mode page, cursor on a row, dial once and stop at the page's `movhu (a1),d0` (0x611a4d0b) that
reads the row's setting id just before it is handed to the settings manager.  Prints what the page is about to pass,
and what the row model object holds.  The camera must already be on the page (stage2-tools/topage.py).

    python -I idat.py <port> <token> <detents>
"""
import os
import struct
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'stage0-tools'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'cp2-tools'))
import omdbg

port, tok = int(sys.argv[1]), sys.argv[2]
det = int(sys.argv[3]) if len(sys.argv) > 3 else 1
d = omdbg.Dbg(port, tok)
c = omdbg.om.Client(port, tok)
SITE = 0x611a4d0b


def gui():
    s = c.status()
    return s.get('phase'), (((s.get('last') or {}).get('record') or {}).get('state_after') or '?')


def u16s(a, n):
    b = d.read(a, 2 * n)
    return struct.unpack('<%dH' % n, b) if isinstance(b, bytes) else b


print('state', gui(), ' 111 =', d.setting(111), ' 902 =', d.setting(902), ' 967 =', d.setting(967))
d.detach()
d.probe(pcs=[])
print('break', d.dbg({'op': 'break', 'pcs': [hex(SITE - 0x10021020)]}))
c.dial('sub', det)
r, t0 = None, time.time()
while time.time() - t0 < 15:
    r = d.dbg({'op': 'cont', 'maxMs': 2500})
    if r and r.get('stop') == 'break':
        break
    if d.dbg({'op': 'state'}).get('state') == 'halted':
        d.dbg({'op': 'resume'})
if not (r and r.get('stop') == 'break'):
    print('the site was not reached by this input')
    d.dbg({'op': 'break', 'pcs': []})
    raise SystemExit(0)
g = r['regs']
d3, a1, sp = int(g['d3'], 16), int(g['a1'], 16), int(g['sp'], 16)
print('AT SITE: d0=%d d1=%d d2=%d d3=0x%x a0=0x%x a1=0x%x' % (int(g['d0'], 16), int(g['d1'], 16), int(g['d2'], 16), d3,
                                                           int(g['a0'], 16), a1))
print('   id the page will pass (u16 at a1):', u16s(a1, 2))
ctx = d3 - 80
print('   ctx 0x%x: +80.. = %s  +92,+94 = %s' % (ctx, u16s(ctx + 80, 8), u16s(ctx + 92, 2)))
rowmodel = int.from_bytes(d.read(ctx + 80, 4), 'little') if False else None
print('   row model (ctx+80 as pointer) 0x%x: %s' % (int.from_bytes(d.read(ctx + 80, 4), 'little'),
                                                u16s(int.from_bytes(d.read(ctx + 80, 4), 'little'), 6)))
r = d.dbg({'op': 'step', 'n': 2})
print('   after the load: d0 =', int(r['regs']['d0'], 16))
print('clear', d.dbg({'op': 'break', 'pcs': []}))
d.dbg({'op': 'resume'})
time.sleep(1.5)
print('after: 7 =', d.setting(7), ' 8 =', d.setting(8), ' 127 =', d.setting(127), ' 968 =', d.setting(968), ' 111 =', d.setting(111), gui())
