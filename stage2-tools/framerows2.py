"""stage 4: run a list of inputs on the picture mode page of one mode and tell, after each, the screen state, the
settings that changed and the edit calls seen at 0x60b7c5fa's entry (every setting id below 1200).

    python -I wprobe.py <port> <token> <mode> "<act;act;...>" [watch ids, default 111,615,616,903,906,968,978,981]
Actions: key:name, sub:n, main:n, wait:seconds.
"""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'stage0-tools'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'cp2-tools'))
import omdbg

port, tok, mode = int(sys.argv[1]), sys.argv[2], int(sys.argv[3])
acts = sys.argv[4].split(';')
IDS = [int(x) for x in sys.argv[5].split(',')] if len(sys.argv) > 5 and sys.argv[5] != 'all' else list(range(0, 1200))
d = omdbg.Dbg(port, tok)
c = omdbg.om.Client(port, tok)
EDIT = 0x60b7c5fa


def gui():
    s = c.status()
    if s.get('phase') != 'running':
        return 'PHASE %s %s' % (s.get('phase'), str(s.get('error'))[:160])
    return ((s.get('last') or {}).get('record') or {}).get('state_after') or '?'


def key(k, wait=0.7):
    c.key(k); time.sleep(wait); c.settle(max_s=3)


def edits():
    h = d.hits(300).get('hits') or []
    out = []
    for x in h:
        g = x['regs']
        d1 = int(g['d1'], 16) & 0xFFFF
        d0 = int(g['d0'], 16) & 0xFFFF
        a1 = int(g['a1'], 16)
        if d0 < 1200:
            out.append((d0, d1, a1 - (1 << 32) if a1 & 0x80000000 else a1))
    return out


if gui() == '?':
    c.power(1); time.sleep(9); key('menu', 2.5)
d.call(0x603e94bd, d0=0, d1=2, a0=111, a1=mode, frame=(0xA0, 12))
time.sleep(1.5)
for _ in range(4):
    for _ in range(6):
        g = gui()
        if 'DIRECT_PICTUREMODE' in g or 'MENU_DTL_SCP' in g or 'SS_MENU/' in g or 'SS_REC/' in g:
            key('menu', 1.8)
        else:
            break
    key('menu', 2.0)
    key('ok', 2.0)
    if 'DIRECT_PICTUREMODE' in gui():
        break
vals = {i: d.setting(i) for i in IDS}
print('mode %d: %s  %s' % (mode, gui(), vals))

PAGE = 0x6246cc90


def cursor():
    part = d.u32s(PAGE + 72, 1)[0]
    w = d.u32s(part + 0x5c, 1)[0]
    return part, w & 0xffff, w >> 16


def sig():
    png = c.frame()
    im = Image.open(io.BytesIO(png)).convert('L')
    px = im.load()
    out = []
    for (a, b) in ((98, 132), (172, 206), (246, 280), (320, 354), (394, 428), (469, 489)):
        h = hashlib.md5()
        n = 0
        for y in range(a, b + 1):
            for x in range(0, 330):
                v = px[x, y]
                h.update(bytes((v,)))
                n += v > 170
        out.append('%s/%3d' % (h.hexdigest()[:4], n))
    return out


import hashlib, io
from PIL import Image
d.detach()
print('start      cursor', cursor(), ' '.join(sig()))
for k in range(1, 17):
    key('down', 0.6)
    print('down %2d    cursor' % k, cursor(), ' '.join(sig()), gui()[:40])
