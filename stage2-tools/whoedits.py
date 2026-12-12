"""Who calls the row/value function with an edit operation: break at <pc>, keep the stops whose d1 is 1..3, print the
return-address chain.  Same method as stage0-tools/chain.py (return addresses are the words above sp that are
instruction addresses), with a filter so the display notifications (d1 = 0) do not drown the answer.

    python -I whoedits.py <port> <token> <e146> <pc> "<pre inputs>" "<traced inputs>"
"""
import os
import re
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'stage0-tools'))
import fwidx
import omdbg

port, tok, body, pc = int(sys.argv[1]), sys.argv[2], sys.argv[3], int(sys.argv[4], 16)
pre, traced = sys.argv[5], sys.argv[6]
im = fwidx.Img(body)
d = omdbg.Dbg(port, tok, body)
c = omdbg.om.Client(port, tok)


def one(cc, act):
    if act.startswith('key:'):
        cc.key(act[4:])
    elif act.startswith('sub:'):
        cc.dial('sub', int(act[4:]))
    then = time.sleep
    then(1.8)
    cc.settle(max_s=5)
    then(0.4)


for a in [x for x in pre.split(';') if x]:
    one(c, a)
print('111 =', d.setting(111))
d.detach()
print('probes cleared', d.probe(pcs=[], mem=[]))
print('break', d.dbg({'op': 'break', 'pcs': [hex(pc - 0x10021020)]}))
fin = [False]


def drive():
    cc = omdbg.om.Client(port, tok)
    for a in [x for x in traced.split(';') if x]:
        one(cc, a)
    fin[0] = True


threading.Thread(target=drive, daemon=True).start()
shown, t0, n = set(), time.time(), 0
while time.time() - t0 < 180:
    r = d.dbg({'op': 'cont', 'maxMs': 4000})
    n += 1
    if not r or r.get('stop') != 'break':
        st = d.dbg({'op': 'state'})
        if st.get('state') == 'halted':
            d.dbg({'op': 'resume'})
        if fin[0]:
            break
        continue
    g = r['regs']
    d0 = int(g['d0'], 16) & 0xFFFF
    if d0 in (0, 2120):
        continue
    st = d.dbg({'op': 'stack', 'words': 220})
    chain = []
    for line in (st.get('stack') or []):
        m = re.match(r'\w+\+0x([0-9a-f]+) 0x[0-9a-f]+: 0x([0-9a-f]+)', str(line))
        if not m:
            continue
        v = int(m.group(2), 16)
        if not (fwidx.BASE <= v < fwidx.BASE + len(im.img)) or im.index(v) < 0:
            continue
        e = im.entry(v)
        if e is not None and (not chain or chain[-1][0] != e):
            chain.append((e, v))
    key = tuple(e for e, _ in chain)
    print('stop %d: d0=0x%x d1=0x%x a0=0x%x a1=0x%x a2=0x%x' % (n, d0, int(g['d1'], 16), int(g['a0'], 16),
                                                              int(g['a1'], 16), int(g['a2'], 16)))
    if key in shown:
        print('   (same chain again)')
        continue
    shown.add(key)
    for e, v in chain[:8]:
        info = im.entry_info(e)
        print('   fn 0x%08x  return 0x%08x  size %s' % (e, v, info[1] if info else '?'))
print('cleared', d.dbg({'op': 'break', 'pcs': []}))
