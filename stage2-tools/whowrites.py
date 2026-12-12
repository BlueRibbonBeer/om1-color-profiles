"""Which code writes a given setting: break at the raw attribute write, keep only the hits whose d0 is the id wanted.

    python -I whowrites.py <port> <token> <e146> <write pc> <id> "<pre inputs>" "<traced input>"
Reads the return-address chain off the stack at each stop (stage 0's chain.py method), prints the stops whose d0
matches, then clears the breakpoint.  Read-only: it does not write memory or call firmware code.
"""
import re
import sys
import threading
import time

import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'stage0-tools'))
import fwidx
import omdbg

port, tok, body, pc, want = int(sys.argv[1]), sys.argv[2], sys.argv[3], int(sys.argv[4], 16), int(sys.argv[5])
pre, traced = sys.argv[6], sys.argv[7]
im = fwidx.Img(body)
d = omdbg.Dbg(port, tok, body)
c = omdbg.om.Client(port, tok)


def one(cc, act):
    if act.startswith('key:'):
        cc.key(act[4:])
    elif act.startswith('sub:'):
        cc.dial('sub', int(act[4:]))
    elif act.startswith('wait:'):
        time.sleep(float(act[5:]))
    time.sleep(1.8)
    cc.settle(max_s=5)
    time.sleep(0.4)


for a in [x for x in pre.split(';') if x]:
    one(c, a)
print('state', d.state()['gui'], ' 111 =', d.setting(111))
print('break', d.dbg({'op': 'break', 'pcs': [hex(pc)]}))
fin = [False]


def drive():
    cc = omdbg.om.Client(port, tok)
    for a in [x for x in traced.split(';') if x]:
        one(cc, a)
    fin[0] = True


threading.Thread(target=drive, daemon=True).start()
shown = set()
t0 = time.time()
n = 0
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
    if d0 != want:
        continue
    st = d.dbg({'op': 'stack', 'words': 200})
    chain = []
    for line in (st.get('stack') or []):
        m = re.match(r'\w+\+0x([0-9a-f]+) 0x[0-9a-f]+: 0x([0-9a-f]+)', str(line))
        if not m:
            continue
        v = int(m.group(2), 16)
        if not (fwidx.BASE <= v < fwidx.BASE + len(im.img)):
            continue
        if im.index(v) < 0:
            continue
        e = im.entry(v)
        if e is not None and (not chain or chain[-1][0] != e):
            chain.append((e, v))
    key = tuple(e for e, _ in chain)
    print('stop %d: d0=0x%x d1=0x%x a0=0x%x a1=0x%x' % (n, d0, int(g['d1'], 16), int(g['a0'], 16), int(g['a1'], 16)))
    if key in shown:
        print('   (same chain again)')
        continue
    shown.add(key)
    for e, v in chain:
        info = im.entry_info(e)
        print('   fn 0x%08x  (entry+? called at 0x%08x)  size %s' % (e, v, info[1] if info else '?'))
print('breakpoints cleared:', d.dbg({'op': 'break', 'pcs': []}))
