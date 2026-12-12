"""OM-3 (E147) reference trace: what the picture-mode refresh and its caller read and write for one input.

    python -I etrace.py <port> <token> "<pre inputs>" "<traced input>" "<restore input>"
    inputs: key:<id> | sub:<n> | cdial:<N> | wait:<s>  (";"-separated)
Breakpoints: the refresh's entry and switch, both dispatchers' calls; cleared at the end.
"""
import json, sys, threading, time
sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
sys.path.insert(0, __import__('os').path.join(__file__.rsplit(__import__('os').sep, 2)[0], 'stage0-tools'))
import omdbg

port, tok, pre, traced, restore = int(sys.argv[1]), sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5]
A = dict(caller=0x604040ff, refresh=0x604032a4, switch=0x60403326, Adisp=0x603f3500, Aret=0x603f3502, Bdisp=0x603f351b, Bret=0x603f351e, TAB_A=0x605bc548, TAB_B=0x605bc560)
names = {int(a): b for a, b in (l.split() for l in open(__import__('os').path.join(__file__.rsplit(__import__('os').sep, 2)[0], 'stage0-tools', 'names-e147.tsv')) if len(l.split()) == 2)}
d = omdbg.Dbg(port, tok, 'e147'); c = omdbg.om.Client(port, tok)


def one(cc, act):
    if act.startswith('key:'): cc.key(act[4:])
    elif act.startswith('sub:'): cc.dial('sub', int(act[4:]))
    elif act.startswith('cdial:'): cc.inp({'type': 'switch', 'id': 'creative_dial', 'value': int(act[6:])})
    elif act.startswith('wait:'): time.sleep(float(act[5:]))
    time.sleep(2.2); cc.settle(max_s=5); time.sleep(0.5)


def reg(r, k):
    v = r.get(k); return int(v, 16) if isinstance(v, str) else (v or 0)


for act in [x for x in pre.split(';') if x]:
    one(c, act)
print('before: 111=%s 897=%s 903=%s 989=%s' % tuple(d.settings([111, 897, 903, 989]).values()))
names_bp = {A['refresh']: 'refresh', A['switch']: 'switch', A['Adisp']: 'A', A['Aret']: 'Aret', A['Bdisp']: 'B', A['Bret']: 'Bret'}
print('break:', d.dbg({'op': 'break', 'pcs': [hex(p) for p in names_bp]}).get('ok'))
log, last, fin = [], [None], [False]


def drive():
    cc = omdbg.om.Client(port, tok)
    for act in [x for x in traced.split(';') if x]: one(cc, act)
    fin[0] = True


threading.Thread(target=drive, daemon=True).start()
t0, n = time.time(), 0
while time.time() - t0 < 240:
    r = d.dbg({'op': 'cont', 'maxMs': 4000}); n += 1
    if not r or r.get('stop') != 'break':
        st = d.dbg({'op': 'state'})
        if st.get('state') == 'halted': d.dbg({'op': 'resume'})
        if fin[0]: break
        time.sleep(0.2); continue
    g = r['regs']; pc = reg(g, 'pc'); k = names_bp.get(pc)
    if k == 'refresh':
        log.append('== refresh(source %d, picture-mode value %d)' % (reg(g, 'd0') & 0xFF, reg(g, 'd1')))
    elif k == 'switch':
        log.append('   switch -> case 0x%08x' % reg(g, 'a0'))
    elif k == 'A':
        a0, a1, d0, d1 = reg(g, 'a0'), reg(g, 'a1'), reg(g, 'd0'), reg(g, 'd1')
        last[0] = '   read  %-44s ->' % names.get(d0 & 0xFFFF, str(d0)); log.append(last[0])
    elif k == 'Aret':
        if last[0]: log[log.index(last[0])] = last[0] + ' %d' % (reg(g, 'd0') if reg(g, 'd0') < 0x80000000 else reg(g, 'd0') - 0x100000000); last[0] = None
    elif k == 'B':
        a0, a2, d0, d1 = reg(g, 'a0'), reg(g, 'a2'), reg(g, 'd0'), reg(g, 'd1')
        log.append('   write %-44s := %d' % (names.get(d0 & 0xFFFF, str(d0)), reg(g, 'a1') if reg(g, 'a1') < 0x80000000 else reg(g, 'a1') - 0x100000000))
    if n > 1200: break
print('detach:', d.detach()); time.sleep(1)
for ln in log: print(ln)
print('after: 111=%s 897=%s 903=%s 989=%s  tone 383/690/382 = %s' % (tuple(d.settings([111, 897, 903, 989]).values()) + (list(d.settings([383, 690, 382]).values()),)))
for act in [x for x in restore.split(';') if x]: one(c, act)
print('restored: %s' % d.settings([111, 897, 903, 989]))
