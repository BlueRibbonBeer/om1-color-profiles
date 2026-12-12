"""stage 4 (wdump): like wbp.py but at every stop dumps NB bytes of words from each address in the DUMPS env var (hex, comma separated), plus a0 when DUMP_A0 is set (stage0-tools/chain.py's method).  A freshly started, blank instance is assumed.

    python -I wbp.py <port> <token> <mode> "<pre inputs>" "<traced inputs>" <pc,pc,...> [max stops]
"""
import os
import re
import sys
import threading
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'stage0-tools'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'cp2-tools'))
import fwidx
import omdbg

port, tok, mode = int(sys.argv[1]), sys.argv[2], int(sys.argv[3])
pre, traced = sys.argv[4], sys.argv[5]
pcs = [int(x, 16) for x in sys.argv[6].split(',')]
limit = int(sys.argv[7]) if len(sys.argv) > 7 else 40
im = fwidx.Img('e146')
d = omdbg.Dbg(port, tok, 'e146')
c = omdbg.om.Client(port, tok)


def gui():
    s = c.status()
    if s.get('phase') != 'running':
        return 'PHASE %s %s' % (s.get('phase'), str(s.get('error'))[:200])
    return ((s.get('last') or {}).get('record') or {}).get('state_after') or '?'


def one(cc, act):
    if act == 'enter':
        for _ in range(4):
            for _ in range(6):
                g = gui()
                if 'DIRECT_PICTUREMODE' in g or 'MENU_DTL_SCP' in g or 'SS_MENU/' in g or 'SS_REC/' in g:
                    one(cc, 'key:menu')
                else:
                    break
            one(cc, 'key:menu')
            one(cc, 'key:ok')
            if 'DIRECT_PICTUREMODE' in gui():
                break
        return
    if act.startswith('mode:'):
        cc.dbg({'op': 'call', 'fn': '0x603e94bd', 'regs': {'d0': 0, 'd1': 2, 'a0': 111, 'a1': int(act[5:])}, 'frame': [0xA0, 12]})
        time.sleep(1.2)
    elif act.startswith('key:'):
        cc.key(act[4:])
    elif act.startswith('sub:'):
        cc.dial('sub', int(act[4:]))
    elif act.startswith('main:'):
        cc.dial('main', int(act[5:]))
    then = time.sleep
    then(1.8)
    cc.settle(max_s=5)
    then(0.4)


if gui() == '?':
    c.power(1); time.sleep(9); one(c, 'key:menu')
d.call(0x603e94bd, d0=0, d1=2, a0=111, a1=mode, frame=(0xA0, 12))
time.sleep(1.5)
for _ in range(4):
    for _ in range(6):
        g = gui()
        if 'DIRECT_PICTUREMODE' in g or 'MENU_DTL_SCP' in g or 'SS_MENU/' in g or 'SS_REC/' in g:
            one(c, 'key:menu')
        else:
            break
    one(c, 'key:menu')
    one(c, 'key:ok')
    if 'DIRECT_PICTUREMODE' in gui():
        break
print('mode %d: %s  111 = %s' % (mode, gui(), d.setting(111)))
for a in [x for x in pre.split(';') if x]:
    one(c, a)
    print('   pre %-10s %s' % (a, gui()[:70]))
d.detach()
d.probe(pcs=[], mem=[])
d.dbg({'op': 'break', 'pcs': [hex(p - 0x10021020) for p in pcs]})
fin = [False]


def drive():
    cc = omdbg.om.Client(port, tok)
    for a in [x for x in traced.split(';') if x]:
        print('--- input %s' % a, flush=True)
        one(cc, a)
    fin[0] = True


threading.Thread(target=drive, daemon=True).start()
shown, t0, n, k = set(), time.time(), 0, 0
DUMPS = [int(x, 16) for x in os.environ.get('DUMPS', '').split(',') if x]
NB = int(os.environ.get('NB', '64'), 0)
while time.time() - t0 < 300 and k < limit:
    r = d.dbg({'op': 'cont', 'maxMs': 4000})
    n += 1
    if not r or r.get('stop') != 'break':
        st = d.dbg({'op': 'state'})
        if st.get('state') == 'halted':
            d.dbg({'op': 'resume'})
        if fin[0] or st.get('state') == 'error' or st.get('error'):
            print('state:', str({kk: v for kk, v in st.items() if kk in ('state', 'error')})[:300])
            break
        continue
    g = r['regs']
    k += 1
    pc = int(g['pc'], 16) if g.get('pc') else 0
    print('stop %d: pc 0x%08x  d0=%s d1=%s d2=%s d3=%s  a0=%s a1=%s a2=%s a3=%s' % (
        k, pc, g.get('d0'), g.get('d1'), g.get('d2'), g.get('d3'), g.get('a0'), g.get('a1'), g.get('a2'), g.get('a3')), flush=True)
    for base in DUMPS + ([int(g['a0'], 16)] if os.environ.get('DUMP_A0') else []) + ([int(g['sp'], 16)] if os.environ.get('DUMP_STACK') else []):
        words = d.u32s(base, NB // 4)
        print('   @0x%08x: %s' % (base, ' '.join('%08x' % (w & 0xffffffff) for w in words)), flush=True)
        if os.environ.get('DUMP_STACK'):
            for i, w in enumerate(words):
                v = w & 0xffffffff
                if 0x62400000 <= v < 0x62500000 and i >= 4 and not os.environ.get('DUMP_NOSUB'):
                    try:
                        sub = d.u32s(v, 12)
                        print('      sp+%03x: %08x -> %s' % (4 * i, v, ' '.join('%08x' % (x & 0xffffffff) for x in sub)), flush=True)
                    except Exception as e:
                        pass
try:
    print('cleared', d.dbg({'op': 'break', 'pcs': []}))
except Exception as e:
    print('clear failed:', e)
print('end: %s' % gui()[:300])

# RESUME_AT_END: never leave the machine halted at a breakpoint
try:
    d.dbg({'op': 'break', 'pcs': []})
except Exception:
    pass
try:
    d.dbg({'op': 'resume'})
except Exception:
    pass
try:
    d.detach()
except Exception:
    pass
