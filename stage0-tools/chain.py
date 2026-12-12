"""Call chains to a function, read from the stack at a breakpoint (stage 0).

    python -I chain.py <port> <token> <e146|e147> <break pc> "<pre inputs>" "<traced input>"
At each stop the words above sp that are instruction addresses in the image are listed as the chain of functions
(innermost first); the session then goes on.  Breakpoints are cleared at the end.
"""
import re, sys, time, json
sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import omdbg, fwidx

port, tok, body, pc, pre, traced = int(sys.argv[1]), sys.argv[2], sys.argv[3], int(sys.argv[4], 16), sys.argv[5], sys.argv[6]
im = fwidx.Img(body)
d = omdbg.Dbg(port, tok, body); c = omdbg.om.Client(port, tok)


def one(cc, act):
    if act.startswith('key:'): cc.key(act[4:])
    elif act.startswith('sub:'): cc.dial('sub', int(act[4:]))
    time.sleep(1.8); cc.settle(max_s=5); time.sleep(0.4)


for a in [x for x in pre.split(';') if x]: one(c, a)
print('state', d.state()['gui'], ' 111 =', d.setting(111))
print('break', d.dbg({'op': 'break', 'pcs': [hex(pc)]}))
fin = [False]
def drive():
    cc = omdbg.om.Client(port, tok)
    for a in [x for x in traced.split(';') if x]: one(cc, a)
    fin[0] = True
import threading
threading.Thread(target=drive, daemon=True).start()
seen, t0, n = set(), time.time(), 0
while time.time() - t0 < 120:
    r = d.dbg({'op': 'cont', 'maxMs': 4000})
    n += 1
    if not r or r.get('stop') != 'break':
        st = d.dbg({'op': 'state'})
        if st.get('state') == 'halted': d.dbg({'op': 'resume'})
        if fin[0]: break
        continue
    g = r['regs']
    st = d.dbg({'op': 'stack', 'words': 160})
    chain = []
    for line in (st.get('stack') or []):
        m = re.match(r'\w+\+0x([0-9a-f]+) 0x[0-9a-f]+: 0x([0-9a-f]+)', str(line))
        if not m: continue
        v = int(m.group(2), 16)
        if not (fwidx.BASE <= v < fwidx.BASE + len(im.img)): continue
        i = im.index(v)
        if i < 0: continue
        e = im.entry(v)
        if e is not None and (not chain or chain[-1][0] != e):
            chain.append((e, v))
    key = tuple(e for e, _ in chain)
    tag = '' if key not in seen else ' (same chain again)'
    seen.add(key)
    print('stop %d: d0=0x%x d1=0x%x a0=0x%x%s' % (n, int(g['d0'], 16), int(g['d1'], 16), int(g['a0'], 16), tag))
    if not tag:
        for e, v in chain:
            info = im.entry_info(e)
            print('      0x%08x  <- return into function 0x%08x (%s, %s callers)' % (v, e, ('%d B' % info[1]) if info else '?', info[2] if info else '?'))
    if len(seen) >= 6: break
print('detach', d.detach())
