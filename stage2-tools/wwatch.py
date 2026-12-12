"""stage 4: stop at the write of one memory-mapped register during inputs on the picture mode page and print the
return-address chain (stage0-tools/chain.py's method).  A freshly started, blank instance is assumed.

    python -I wwatch.py <port> <token> <mode> "<pre inputs>" "<traced inputs>" <addr> [len]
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
ADDRS = [int(x, 16) for x in sys.argv[6].split(',')]
ln = int(sys.argv[7]) if len(sys.argv) > 7 else 4
im = fwidx.Img('e146')
d = omdbg.Dbg(port, tok, 'e146')
c = omdbg.om.Client(port, tok)


def gui():
    s = c.status()
    if s.get('phase') != 'running':
        return 'PHASE %s %s' % (s.get('phase'), str(s.get('error'))[:160])
    return ((s.get('last') or {}).get('record') or {}).get('state_after') or '?'


def one(cc, act):
    if act.startswith('key:'):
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
print('after the pre inputs: 111 = %s  615 = %s' % (d.setting(111), d.setting(615)))
d.detach()
d.probe(pcs=[], mem=[])
print("watch", d.dbg({"op": "watch", "list": [{"addr": hex(a), "len": ln, "action": "stop"} for a in ADDRS]}))
fin = [False]


def drive():
    cc = omdbg.om.Client(port, tok)
    for a in [x for x in traced.split(';') if x]:
        one(cc, a)
    fin[0] = True


threading.Thread(target=drive, daemon=True).start()
shown, t0, n = set(), time.time(), 0
while time.time() - t0 < 240:
    r = d.dbg({'op': 'cont', 'maxMs': 4000})
    n += 1
    stop = (r or {}).get('stop')
    if stop not in ('watch', 'break'):
        st = d.dbg({'op': 'state'})
        if st.get('state') == 'halted':
            d.dbg({'op': 'resume'})
        if fin[0] or st.get('state') == 'error' or st.get('error'):
            print('state:', str({k: v for k, v in st.items() if k in ('state', 'error')})[:900])
            if fin[0] or st.get('state') == 'error' or st.get('error'):
                break
        continue
    g = r.get('regs') or {}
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
    pc = int(g.get('pc', '0'), 16) if g.get('pc') else 0
    key = (stop, tuple(e for e, _ in chain))
    print('stop %d (%s): pc 0x%08x  d0=%s d1=%s a0=%s a1=%s  watch %s' % (
        n, stop, pc, g.get('d0'), g.get('d1'), g.get('a0'), g.get('a1'), str(r.get('watch'))[:200]))
    if key in shown:
        print('   (same chain again)')
        continue
    shown.add(key)
    for e, v in chain[:12]:
        info = im.entry_info(e)
        print('   fn 0x%08x  return 0x%08x  size %s' % (e, v, info[1] if info else '?'))
print('cleared', d.dbg({'op': 'watch', 'list': []}))
print('end: %s  111 = %s  615 = %s' % (gui(), d.setting(111), d.setting(615)))


def json_short(st):
    return str({k: v for k, v in st.items() if k in ('state', 'error')})[:600]
