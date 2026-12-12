"""stage 2: break at a function's entry for one input and print the chain of return addresses above sp (the callers),
innermost first.  Same method as stage0-tools/chain.py, without its threads, and it reports every stop.

    python -I callers.py <port> <token> <runtime pc> "<input>" [stops]
input: sub:<n> | key:<id>
"""
import os
import re
import struct
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'stage0-tools'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'cp2-tools'))
import fwidx
import omdbg

port, tok, pc = int(sys.argv[1]), sys.argv[2], int(sys.argv[3], 16)
act = sys.argv[4]
stops = int(sys.argv[5]) if len(sys.argv) > 5 else 4
im = fwidx.Img('e146')
d = omdbg.Dbg(port, tok)
c = omdbg.om.Client(port, tok)
d.detach()
d.probe(pcs=[])
print('break', d.dbg({'op': 'break', 'pcs': [hex(pc - 0x10021020)]}))
time.sleep(0.2)
if act.startswith('sub:'):
    c.dial('sub', int(act[4:]))
else:
    c.inp({'type': 'key', 'id': act[4:], 'action': 'down'})
seen, t0, n = set(), time.time(), 0
while time.time() - t0 < 25 and n < stops:
    r = d.dbg({'op': 'cont', 'maxMs': 2500})
    if not r or r.get('stop') != 'break':
        st = d.dbg({'op': 'state'})
        if st.get('state') == 'halted':
            d.dbg({'op': 'resume'})
        continue
    n += 1
    g = r['regs']
    sp = int(g['sp'], 16)
    b = d.read(sp, 4 * 400)
    chain = []
    for i in range(0, len(b), 4):
        v = struct.unpack_from('<I', b, i)[0]
        if not (fwidx.BASE <= v < fwidx.BASE + len(im.img)) or im.index(v) < 0:
            continue
        e = im.entry(v)
        if e is not None and (not chain or chain[-1][0] != e):
            chain.append((e, v, (sp + i) - sp))
    print('stop %d: d0=%d d1=%d a0=0x%x a1=0x%x' % (n, int(g['d0'], 16) & 0xFFFF, int(g['d1'], 16) & 0xFFFF, int(g['a0'], 16), int(g['a1'], 16)))
    for e, v, off in chain[:14]:
        info = im.entry_info(e)
        print('     fn 0x%08x  returnaddr 0x%08x  (sp+%d)  size %s' % (e, v, off, info[1] if info else '?'))
if not act.startswith('sub:'):
    c.inp({'type': 'key', 'id': act[4:], 'action': 'up'})
print('cleared', d.dbg({'op': 'break', 'pcs': []}))
d.dbg({'op': 'resume'})
time.sleep(1.2)
c.settle(max_s=4)
