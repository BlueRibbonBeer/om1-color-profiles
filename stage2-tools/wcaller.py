"""stage 4 (the real wheel): the TRUE caller chain of a function, one level at a time: break at the function's entry,
read the return address at (sp) (the exact caller), then break at that caller's entry and repeat.

    python -I wcaller.py <port> <token> <mode> <pc> [levels] [first trigger, default key:down] [re-trigger, default key:up;key:down]
A freshly started, blank instance is assumed; the page of <mode> is opened first (cursor on the Picture Mode row).
"""
import os
import sys
import threading
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'stage0-tools'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'cp2-tools'))
import fwidx
import omdbg

port, tok, mode = int(sys.argv[1]), sys.argv[2], int(sys.argv[3])
pc0 = int(sys.argv[4], 16)
levels = int(sys.argv[5]) if len(sys.argv) > 5 else 8
first = sys.argv[6] if len(sys.argv) > 6 else 'key:down'
retrig = sys.argv[7] if len(sys.argv) > 7 else 'key:up;key:down'
im = fwidx.Img('e146')
d = omdbg.Dbg(port, tok, 'e146')
c = omdbg.om.Client(port, tok)


def gui():
    s = c.status()
    if s.get('phase') != 'running':
        return 'PHASE %s %s' % (s.get('phase'), str(s.get('error'))[:200])
    return ((s.get('last') or {}).get('record') or {}).get('state_after') or '?'


def one(act, wait=1.5):
    if act.startswith('key:'):
        c.key(act[4:]); time.sleep(wait)
    elif act.startswith('sub:'):
        c.dial('sub', int(act[4:])); time.sleep(1.5)
    elif act.startswith('main:'):
        c.dial('main', int(act[5:])); time.sleep(1.5)
    c.settle(max_s=5)


def run(acts):
    for a in acts.split(';'):
        if a:
            one(a)


def u32(a):
    r = d.u32s(a, 1)
    return (r[0] & 0xffffffff) if r and isinstance(r[0], int) else None


if gui() == '?':
    c.power(1); time.sleep(9)
if not os.environ.get('ARM_FIRST'):
    d.call(0x603e94bd, d0=0, d1=2, a0=111, a1=mode, frame=(0xA0, 12))
    time.sleep(1.5)
    for _ in range(4):
        for _ in range(6):
            g = gui()
            if 'DIRECT_PICTUREMODE' in g or 'MENU_DTL_SCP' in g or 'SS_MENU/' in g or 'SS_REC/' in g:
                one('key:menu', 1.8)
            else:
                break
        one('key:menu', 2.0)
        one('key:ok', 2.0)
        if 'DIRECT_PICTUREMODE' in gui():
            break
print('mode %d: %s%s' % (mode, gui()[:60], '  (armed first)' if os.environ.get('ARM_FIRST') else ''), flush=True)


def hit_at(pc, acts):
    """break at pc (runtime), run acts in a thread, return regs at the stop or None"""
    d.detach()
    d.probe(pcs=[], mem=[])
    d.dbg({'op': 'break', 'pcs': [hex(pc)]})          # break takes run-time addresses (it echoes them back)
    res = [None]

    def drive():
        cc = omdbg.om.Client(port, tok)
        run(acts)
    th = threading.Thread(target=drive, daemon=True)
    th.start()
    t0 = time.time()
    out = None
    while time.time() - t0 < 150:
        r = d.dbg({'op': 'cont', 'maxMs': 3000})
        if r and r.get('stop') == 'break':
            out = r
            break
        st = d.dbg({'op': 'state'})
        if st.get('state') == 'halted':
            d.dbg({'op': 'resume'})
        if not th.is_alive() and time.time() - t0 > 6:
            break
    th.join(timeout=20)
    d.dbg({'op': 'break', 'pcs': []})
    try:
        d.dbg({'op': 'resume'})
    except Exception:
        pass
    time.sleep(0.5)
    try:
        c.settle(max_s=4)
    except Exception:
        pass
    return out


pc, trig, chain = pc0, first, []
for lvl in range(levels):
    g = hit_at(pc, trig)
    trig = retrig
    if not g:
        print('level %d: 0x%08x was not reached' % (lvl, pc))
        break
    print('   stop record: %s' % str({k: v for k, v in g.items() if k != 'regs'})[:300], flush=True)
    g = g['regs']
    print('   pc=%s sp=%s' % (g.get('pc'), g.get('sp')), flush=True)
    sp = int(g['sp'], 16)
    words = d.u32s(sp, 16)
    print('   stack at sp: %s' % ' '.join('%08x' % (w & 0xffffffff) for w in words), flush=True)
    ret = u32(sp)
    ent = im.entry(ret) if ret else None
    print('level %d: fn 0x%08x  entry regs d0=%s d1=%s d2=%s d3=%s a0=%s a1=%s a2=%s a3=%s' % (
        lvl, pc, g['d0'], g['d1'], g['d2'], g['d3'], g['a0'], g['a1'], g['a2'], g['a3']), flush=True)
    if not ret or not (fwidx.BASE <= ret < fwidx.BASE + len(im.img)):
        print('   return address 0x%08x is outside the firmware' % (ret or 0))
        break
    print('   called from 0x%08x  (function 0x%08x, size %s)' % (ret, ent, im.entry_info(ent)[1] if ent else '?'), flush=True)
    chain.append((pc, ret, ent))
    if ent == pc or (ent and ent in [x[2] for x in chain]):
        break
    pc = ent
print('chain (inner first): ' + ' <- '.join('0x%08x' % x[0] for x in chain))
d.detach()
