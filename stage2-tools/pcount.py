"""stage 4: how many times each pc is hit per action (non-stopping probes).
    python -I pcount.py <port> <token> <mode> "<act;act;...>" <pc> [<pc> ...]
"""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'stage0-tools'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'cp2-tools'))
import omdbg

port, tok, mode = int(sys.argv[1]), sys.argv[2], int(sys.argv[3])
acts = sys.argv[4].split(';')
PCS = [int(x, 0) for x in sys.argv[5:]]
d = omdbg.Dbg(port, tok, 'e146')
c = omdbg.om.Client(port, tok)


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
one('key:menu', 2.0); one('key:ok', 2.0)
print('page: %s' % gui()[:60], flush=True)
names = {p: '%x' % p for p in PCS}
for i, p in enumerate(PCS):
    names[p] = os.environ.get('N%d' % i, '%x' % p)
d.probe(pcs=PCS)
time.sleep(0.3)
d.hits(5)
for a in acts:
    one(a)
    hs = d.hits(5000).get('hits') or []
    cnt = {}
    for h in hs:
        p = int(h['pc'], 16) + 0x10021020
        cnt[p] = cnt.get(p, 0) + 1
    print('%-10s %-44s  %s' % (a, gui()[:44], '  '.join('%s=%d' % (names.get(p, '%x' % p), n) for p, n in sorted(cnt.items())) or '(no hits)'), flush=True)
d.probe(pcs=[])
d.detach()
