"""stage 4 (CPU wheel): who draws the picture-mode page?  Non-stopping probes on the low-level OSD primitives, each
hit carrying N stack words, so every hit shows its caller chain.

    python -I ppaint.py <port> <token> <mode> "<act;act;...>" [words]
A freshly started, blank instance is assumed; the page of <mode> is opened first (cursor on the Picture Mode row).
"""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'stage0-tools'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'cp2-tools'))
import fwidx
import omdbg

port, tok, mode = int(sys.argv[1]), sys.argv[2], int(sys.argv[3])
acts = sys.argv[4].split(';')
words = int(sys.argv[5]) if len(sys.argv) > 5 else 6
d = omdbg.Dbg(port, tok, 'e146')
c = omdbg.om.Client(port, tok)
im = fwidx.Img('e146')
LO, HI = fwidx.BASE, fwidx.BASE + len(im.img)
_t = im.t
RETS = set(int(x) for x in (_t['addr'][_t['kind'] == 1].astype(object) + _t['len'][_t['kind'] == 1].astype(object)))
CALLS = {int(a) + int(l): int(tg) for a, l, tg in zip(_t['addr'][_t['kind'] == 1], _t['len'][_t['kind'] == 1], _t['target'][_t['kind'] == 1])}
LOW = [0x6103dc25, 0x6103dd39, 0x6103df4d, 0x6103e238, 0x6103e5f1, 0x6103e843, 0x6103e99e, 0x6103eb37,
       0x6103ecfa, 0x6103ecff, 0x6103ed0c, 0x6103ed48, 0x6103ed67, 0x6103ee3a]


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


def fn(a):
    e = im.entry(a) if LO <= a < HI else None
    return '0x%08x' % e if e else None


if gui() == '?':
    c.power(1); time.sleep(9); one('key:menu', 2.5)
d.call(0x603e94bd, d0=0, d1=2, a0=111, a1=mode, frame=(0xA0, 12))
time.sleep(1.5)
for _ in range(6):
    g = gui()
    if 'DIRECT_PICTUREMODE' in g or 'MENU_DTL_SCP' in g or 'SS_MENU/' in g or 'SS_REC/' in g:
        one('key:menu', 1.8)
    else:
        break
print('before the page: %s' % gui()[:60], flush=True)
one('key:menu', 2.0); one('key:ok', 2.0)
print('page: %s' % gui()[:60], flush=True)
PCS = LOW
d.probe(pcs=PCS, stack=[[hex(p), words] for p in PCS])
time.sleep(0.3)
d.hits(5)
for a in acts:
    one(a)
    hs = d.hits(2000).get('hits') or []
    print('--- %s  (%d hits)  %s' % (a, len(hs), gui()[:44]), flush=True)
    seen = {}
    for h in hs:
        pc = int(h['pc'], 16) + 0x10021020
        st = [int(x, 16) if isinstance(x, str) else x for x in (h.get('stack') or [])]
        chain = []
        for w in st:
            if w in RETS:
                e = fn(w)
                if e and (not chain or chain[-1][0] != int(e, 16)):
                    chain.append((int(e, 16), w - int(e, 16)))
        key = (pc, tuple(chain))
        seen[key] = seen.get(key, 0) + 1
    for (pc, chain), n in sorted(seen.items(), key=lambda kv: -kv[1])[:int(os.environ.get('UNIQ', '40'))]:
        print('   %3dx %-9s <- %s' % (n, '%x' % pc, ' <- '.join('%x+%x' % (e, off) for e, off in chain)), flush=True)
    print('   %d hits, %d distinct chains' % (len(hs), len(seen)))
d.probe(pcs=[])
d.detach()
