"""stage 4: what do the probe's rectangles write into the OSD surfaces?  Compares the three OSD banks (1664 x 1200, 8-bit)
around a repaint with and without a table.
    python -I osddiff.py <port> <token> <mode> "x1,y1,x2,y2,style,index[;...]"
"""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'stage0-tools'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'cp2-tools'))
import omdbg

TBLP, COUNT, TBL = 0x62c80000, 0x62c80004, 0x62c80010
BANKS = [0xB7C31000, 0xB7862000, 0xB7493000, 0xB72AB800]
STRIDE, H = 1664, 1200
port, tok, mode = int(sys.argv[1]), sys.argv[2], int(sys.argv[3])
rects = [(lambda t: tuple(t + [0xffff, 0, 0xffff, 0xffff, 0][len(t) - 6:]))([int(v, 0) for v in m.split(',')]) for m in sys.argv[4].split(';') if m]
d = omdbg.Dbg(port, tok, 'e146')
c = omdbg.om.Client(port, tok)


def gui():
    s = c.status()
    if s.get('phase') != 'running':
        return 'PHASE %s %s' % (s.get('phase'), str(s.get('error'))[:200])
    return ((s.get('last') or {}).get('record') or {}).get('state_after') or '?'


def one(act, wait=1.0):
    if act.startswith('key:'):
        c.key(act[4:]); time.sleep(wait)
    elif act.startswith('sub:'):
        c.dial('sub', int(act[4:])); time.sleep(1.0)
    c.settle(max_s=4)


def snap():
    out = []
    for b in BANKS:
        try:
            data = d.read(b, STRIDE * 900)
        except Exception as e:
            data = None
        out.append(data)
    return out


def set_table(rs):
    if not rs:
        d.write(TBLP, ((0).to_bytes(4, 'little') * 2).hex())
        return
    data = b''.join(int(v & 0xffff).to_bytes(2, 'little') for r in rs for v in r)
    d.write(TBL, data.hex())
    d.write(TBLP, ((TBL).to_bytes(4, 'little') + len(rs).to_bytes(4, 'little')).hex())


if gui() == '?':
    c.power(1); time.sleep(9); one('key:menu', 2.5)
set_table([])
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
one('key:down'); one('key:up'); one('key:down')
a = snap()
print('sizes:', [len(x) if isinstance(x, bytes) else str(x)[:60] for x in a], flush=True)
one('key:up')
set_table(rects)
one('key:down')
b = snap()
hist = {}
for bi, (x, y) in enumerate(zip(a, b)):
    if not isinstance(x, bytes) or x == y:
        continue
    n = 0
    box = None
    trans = {}
    for i in range(0, len(x)):
        if x[i] != y[i]:
            n += 1
            yy, xx = divmod(i, STRIDE)
            box = (xx, yy, xx, yy) if box is None else (min(box[0], xx), min(box[1], yy), max(box[2], xx), max(box[3], yy))
            trans[(x[i], y[i])] = trans.get((x[i], y[i]), 0) + 1
    hist[bi] = (n, box, sorted(trans.items(), key=lambda kv: -kv[1])[:8])
for bi, (n, box, tr) in hist.items():
    print('bank %d (%08x): %d bytes differ, box %s, transitions %s' % (bi, BANKS[bi], n, box, tr))
if not hist:
    print('no bank changed beyond the clean repaint')
# which rows / columns changed in each bank (pattern of the change)
for bi in range(len(a)):
    x0, y0 = a[bi], b[bi]
    if not isinstance(x0, bytes) or x0 == y0:
        continue
    rows = {}
    for i in range(len(x0)):
        if x0[i] != y0[i]:
            yy, xx = divmod(i, STRIDE)
            rows.setdefault(yy, []).append(xx)
    ys = sorted(rows)
    print('bank %d: changed rows %d..%d (%d rows); sample: %s' % (bi, ys[0], ys[-1], len(ys), ', '.join('%d:%d..%d' % (y, min(rows[y]), max(rows[y])) for y in ys[:3] + ys[len(ys) // 2:len(ys) // 2 + 2] + ys[-2:])))
    # a column profile at mid-x
    ymid = ys[len(ys) // 2]
    xmid = (min(rows[ymid]) + max(rows[ymid])) // 2
    col = [(yy, y0[yy * STRIDE + xmid], y0[yy * STRIDE + xmid + 1]) for yy in ys[:6]]
    print('   at x=%d: first changed rows (y, before, after): %s' % (xmid, col))
    inside = [(yy, x0[yy * STRIDE + xmid]) for yy in range(ys[0] + 5, ys[0] + 8)]
    print('   interior rows near top: %s ; after values: %s' % (inside, [y0[yy * STRIDE + xmid] for yy, _ in inside]))
set_table([])
d.detach()
