"""stage 4: who writes which setting when inputs run on the picture mode page of one mode.  A freshly started, blank
instance is assumed.  Break at 0x60b7c5fa (the edit function), keep the stops whose setting id is in the given set
and print the return-address chain (the method of stage0-tools/chain.py).

    python -I wchain.py <port> <token> <mode> "<pre inputs>" "<traced inputs>" <id,id,...>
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
want = {int(x) for x in sys.argv[6].split(',')}
im = fwidx.Img('e146')                 # the stock instruction table: the hook code never appears in these chains
d = omdbg.Dbg(port, tok, 'e146')
c = omdbg.om.Client(port, tok)
EDIT = int(os.environ.get('PC', '0x60b7c5fa'), 16)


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
d.detach()
d.probe(pcs=[], mem=[])
d.dbg({'op': 'break', 'pcs': [hex(EDIT - 0x10021020)]})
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
    if not r or r.get('stop') != 'break':
        st = d.dbg({'op': 'state'})
        if st.get('state') == 'halted':
            d.dbg({'op': 'resume'})
        if fin[0]:
            break
        continue
    g = r['regs']
    d0 = int(g['d0'], 16) & 0xFFFF
    d1 = int(g['d1'], 16) & 0xFFFF
    a1 = int(g['a1'], 16)
    if d0 not in want:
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
    print('stop %d: id %d kind %d value %d  a0=0x%x a2=0x%x' % (n, d0, d1, a1 - (1 << 32) if a1 & 0x80000000 else a1,
                                                           int(g['a0'], 16), int(g['a2'], 16)))
    if key in shown:
        print('   (same chain again)')
        continue
    shown.add(key)
    for e, v in chain[:10]:
        info = im.entry_info(e)
        print('   fn 0x%08x  return 0x%08x  size %s' % (e, v, info[1] if info else '?'))
print('cleared', d.dbg({'op': 'break', 'pcs': []}))
print('end: %s  111 = %s  615 = %s  616 = %s' % (gui(), d.setting(111), d.setting(615), d.setting(616)))
