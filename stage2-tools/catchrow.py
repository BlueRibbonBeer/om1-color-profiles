"""stage 2: catch an edit call into the row function and show what the caller passed (registers, and the small
structures they point at).  Used to find where the row's setting id is computed.

    python -I catchrow.py <port> <token> "<pre inputs>" "<traced inputs>"
"""
import os
import struct
import sys
import threading
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'stage0-tools'))
import omdbg

port, tok = int(sys.argv[1]), sys.argv[2]
pre, traced = sys.argv[3], sys.argv[4]
ROW = 0x60b7c5fa
d = omdbg.Dbg(port, tok)
c = omdbg.om.Client(port, tok)


def one(cc, act):
    if act.startswith('key:'):
        cc.key(act[4:])
    elif act.startswith('sub:'):
        cc.dial('sub', int(act[4:]))
    else:
        time.sleep(float(act[5:]))
    time.sleep(1.6)
    cc.settle(max_s=5)
    time.sleep(0.3)


for a in [x for x in pre.split(';') if x]:
    one(c, a)
print('111 =', d.setting(111))
d.detach()
d.probe(pcs=[], mem=[])
print('break', d.dbg({'op': 'break', 'pcs': [hex(ROW - 0x10021020)]}))
fin = [False]


def drive():
    cc = omdbg.om.Client(port, tok)
    for a in [x for x in traced.split(';') if x]:
        one(cc, a)
    fin[0] = True


threading.Thread(target=drive, daemon=True).start()
t0, n = time.time(), 0
while time.time() - t0 < 120:
    r = d.dbg({'op': 'cont', 'maxMs': 4000})
    n += 1
    if not r or r.get('stop') != 'break':
        if d.dbg({'op': 'state'}).get('state') == 'halted':
            d.dbg({'op': 'resume'})
        if fin[0]:
            break
        continue
    g = r['regs']
    reg = {k: int(g[k], 16) for k in ('d0', 'd1', 'd2', 'd3', 'a0', 'a1', 'a2', 'a3', 'sp')}
    if (reg['d0'] & 0xFFFF) in (0, 2120):
        continue
    print('stop %d: d0=%d d1=%d d2=0x%x d3=0x%x a0=0x%x a1=0x%x a2=0x%x a3=0x%x sp=0x%x' % (
        n, reg['d0'] & 0xFFFF, reg['d1'] & 0xFFFF, reg['d2'], reg['d3'], reg['a0'], reg['a1'], reg['a2'], reg['a3'], reg['sp']))
    for name in ('a0', 'a1', 'a2', 'a3'):
        p = reg[name]
        b = d.read(p, 32)
        if isinstance(b, bytes):
            print('   [%s] %s  u16=%s' % (name, b.hex(' '), [struct.unpack_from('<H', b, i)[0] for i in range(0, 32, 2)]))
print('cleared', d.dbg({'op': 'break', 'pcs': []}))
