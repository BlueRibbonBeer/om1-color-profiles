"""stage 4: who writes a RAM range during actions?  Memory probes (kind w/rw) with stack capture at the hit.
    python -I pmemw.py <port> <token> "<act;act;...>" <addr> <len> [<addr> <len> ...]
"""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'stage0-tools'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'cp2-tools'))
import fwidx
import omdbg

port, tok = int(sys.argv[1]), sys.argv[2]
acts = sys.argv[3].split(';')
rest = sys.argv[4:]
RANGES = [(int(rest[i], 0), int(rest[i + 1], 0)) for i in range(0, len(rest), 2)]
d = omdbg.Dbg(port, tok, 'e146')
c = omdbg.om.Client(port, tok)
im = fwidx.Img('e146')
LO, HI = fwidx.BASE, fwidx.BASE + len(im.img)
_t = im.t
RETS = set(int(x) for x in (_t['addr'][_t['kind'] == 1].astype(object) + _t['len'][_t['kind'] == 1].astype(object)))


def gui():
    s = c.status()
    if s.get('phase') != 'running':
        return 'PHASE %s %s' % (s.get('phase'), str(s.get('error'))[:200])
    return ((s.get('last') or {}).get('record') or {}).get('state_after') or '?'


def one(act, wait=1.2):
    if act.startswith('key:'):
        c.key(act[4:]); time.sleep(wait)
    elif act.startswith('sub:'):
        c.dial('sub', int(act[4:])); time.sleep(1.2)
    elif act.startswith('main:'):
        c.dial('main', int(act[5:])); time.sleep(1.2)
    c.settle(max_s=4)


for a, n in RANGES:
    print('%08x: %s' % (a, d.read(a, n).hex(' ', 4)))
d.probe(mem=[{'addr': hex(a), 'len': n, 'kind': 'w'} for a, n in RANGES])
time.sleep(0.3)
d.hits(5)
for act in acts:
    one(act)
    hs = d.hits(3000).get('hits') or []
    seen = {}
    for h in hs:
        w = int(h['value'], 16) if isinstance(h.get('value'), str) else h.get('value')
        key = (h.get('range'), h.get('dir'), w)
        seen.setdefault(key, []).append(h)
    print('--- %s: %d writes (%d distinct)  %s' % (act, len(hs), len(seen), gui()[:40]), flush=True)
    for (rng, dr, w), hl in list(seen.items())[:20]:
        h = hl[0]
        st = [int(x, 16) if isinstance(x, str) else x for x in (h.get('stack') or [])]
        chain = []
        for x in st:
            if x in RETS:
                e = im.entry(x)
                if e and (not chain or chain[-1][0] != e):
                    chain.append((e, x - e))
        print('   %s %s value %08x x%d  regs d0=%s d1=%s a0=%s a1=%s a2=%s a3=%s  <- %s' % (
            rng, dr, (w or 0) & 0xffffffff, len(hl), h['regs']['d0'], h['regs']['d1'], h['regs']['a0'], h['regs']['a1'],
            h['regs']['a2'], h['regs']['a3'], ' <- '.join('%x+%x' % (e, off) for e, off in chain)), flush=True)
d.probe(mem=[])
for a, n in RANGES:
    print('%08x: %s' % (a, d.read(a, n).hex(' ', 4)))
d.detach()
