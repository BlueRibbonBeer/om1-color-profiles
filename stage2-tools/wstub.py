"""stage 4: break at the zone stub's entry while (re-)entering the page and moving the cursor; for each call print
what the stub sees: a0/d2, *(a0+72), and the {count, index} pairs at a0+0x5c and at *(a0+72)+0x5c.
    python -I wstub.py <port> <token> <mode> "<inputs>" [max stops]"""
import os
import sys
import threading
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'stage0-tools'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'cp2-tools'))
import omdbg

port, tok, mode = int(sys.argv[1]), sys.argv[2], int(sys.argv[3])
traced = sys.argv[4]
limit = int(sys.argv[5]) if len(sys.argv) > 5 else 20
d = omdbg.Dbg(port, tok, 'e146')
c = omdbg.om.Client(port, tok)
STUB = int(os.environ.get('STUB', '0x6030f480'), 16)


def gui():
    s = c.status()
    if s.get('phase') != 'running':
        return 'PHASE %s %s' % (s.get('phase'), str(s.get('error'))[:160])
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
    then = time.sleep
    then(1.5)
    cc.settle(max_s=5)
    then(0.3)


def u32(a):
    r = d.u32s(a, 1)
    return (r[0] & 0xffffffff) if r and isinstance(r[0], int) else None


def ci(a):
    w = u32(a + 0x5c) if a and 0x62000000 <= a < 0x63000000 else None
    return (w & 0xffff, w >> 16) if w is not None else None


def chain():
    import re
    st = d.dbg({'op': 'stack', 'words': 120})
    out = []
    for line in (st.get('stack') or []):
        m = re.match(r'\w+\+0x([0-9a-f]+) 0x[0-9a-f]+: 0x([0-9a-f]+)', str(line))
        if m:
            v = int(m.group(2), 16)
            if 0x61000000 <= v < 0x61500000 and not any(abs(v - w) < 8 for w in out):
                out.append(v)
    return out[:7]


import os
if os.environ.get('ARM_FIRST'):
    # no navigation: arm the breakpoint now and let the traced inputs build the page for the first time
    pass
else:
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
print('mode %d: %s' % (mode, gui()[:60]), flush=True)
d.detach()
d.probe(pcs=[], mem=[])
d.dbg({'op': 'break', 'pcs': [hex(STUB - 0x10021020)]})
fin = [False]


def drive():
    cc = omdbg.om.Client(port, tok)
    for a in traced.split(';'):
        if a:
            print('--- input %s' % a, flush=True)
            one(cc, a)
    fin[0] = True


threading.Thread(target=drive, daemon=True).start()
t0, k = time.time(), 0
while time.time() - t0 < 400 and k < limit:
    r = d.dbg({'op': 'cont', 'maxMs': 4000})
    if not r or r.get('stop') != 'break':
        st = d.dbg({'op': 'state'})
        if st.get('state') == 'halted':
            d.dbg({'op': 'resume'})
        if fin[0]:
            break
        continue
    g = r['regs']
    k += 1
    a0 = int(g['a0'], 16); d2 = int(g['d2'], 16); d0 = int(g['d0'], 16); a2 = int(g['a2'], 16); a3 = int(g['a3'], 16)
    p72 = u32(d2 + 72) if 0x62000000 <= d2 < 0x63000000 else None
    print('stop %2d: d0(key)=%d a0=0x%08x d2=0x%08x a2=0x%08x a3=0x%08x  *(d2+72)=%s  ci(d2)=%s ci(*(d2+72))=%s ci(a2)=%s ci(a3)=%s  ret-to %s' % (
        k, d0 & 0xffff, a0, d2, a2, a3, '0x%08x' % p72 if p72 else None, ci(d2), ci(p72), ci(a2), ci(a3),
        ' '.join('%08x' % x for x in chain())), flush=True)
d.dbg({'op': 'break', 'pcs': []})
d.dbg({'op': 'resume'})
d.detach()
