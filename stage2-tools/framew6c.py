"""stage 4, W6: with the cursor ON the cursor row, set 615 to several values with the debug writer, refresh the row
(cursor off and on again), and describe the bottom value area (y 440..600) of each frame: the bright connected
components (count, x range, width, height), to tell digits from swatches without looking at the picture.
    python -I framew6c.py <port> <token>
"""
import os
import sys
import time

from PIL import Image

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'stage0-tools'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'cp2-tools'))
import omdbg

port, tok = int(sys.argv[1]), sys.argv[2]
outdir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'stage2-out', 'frames-w6')
os.makedirs(outdir, exist_ok=True)
d = omdbg.Dbg(port, tok, 'e146')
c = omdbg.om.Client(port, tok)


def gui():
    s = c.status()
    if s.get('phase') != 'running':
        return 'PHASE %s %s' % (s.get('phase'), str(s.get('error'))[:160])
    return ((s.get('last') or {}).get('record') or {}).get('state_after') or '?'


def key(k, wait=0.7):
    c.key(k); time.sleep(wait); c.settle(max_s=3)


def comps(name, y0=440, y1=600, thr=150):
    png = c.frame()
    open(os.path.join(outdir, name + '.png'), 'wb').write(png)
    im = Image.open(io.BytesIO(png)).convert('RGB')
    px = im.load()
    W, H = im.size
    on = set()
    for y in range(y0, min(y1, H)):
        for x in range(W):
            r, g, b = px[x, y]
            if (r + g + b) // 3 >= thr:
                on.add((x, y))
    out = []
    while on:
        seed = on.pop()
        stack = [seed]
        xs = [seed[0], seed[0]]
        ys = [seed[1], seed[1]]
        n = 1
        while stack:
            x, y = stack.pop()
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                p = (x + dx, y + dy)
                if p in on:
                    on.discard(p)
                    stack.append(p)
                    n += 1
                    xs[0] = min(xs[0], p[0]); xs[1] = max(xs[1], p[0])
                    ys[0] = min(ys[0], p[1]); ys[1] = max(ys[1], p[1])
        out.append((xs[0], xs[1], ys[0], ys[1], n))
    out.sort()
    return out


import io


def page(mode):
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


def show(name):
    cs = comps(name)
    big = [c_ for c_ in cs if c_[4] >= 12]
    print('   %-22s %3d components; %d of >= 12 px: %s' % (
        name, len(cs), len(big), ' '.join('[x%d..%d y%d..%d n%d]' % c_ for c_ in big[:14])))


if gui() == '?':
    c.power(1); time.sleep(9); key('menu', 2.5)
page(54)
for k in range(3):
    key('down', 0.6)
print('cursor row, 615 = %s' % d.setting(615))
show('c-cursor-start')
for val in (0, 1, 9, 10, 15, 19, 20, 29):
    d.call(0x603e94bd, d0=0, d1=2, a0=615, a1=val, frame=(0xA0, 12))
    time.sleep(0.3)
    key('down', 0.5); key('up', 0.5)
    print('615 = %2d (read back %s)' % (val, d.setting(615)))
    show('c-cursor-%02d' % val)
key('down', 0.5)
print('value row, 615 = %s -> zone %d' % (d.setting(615), [0, 0, 0, 1, 1, 2, 2, 2, 3, 3, 4, 4, 4, 5, 5, 6, 6, 6, 7, 7, 8, 8, 8, 9, 9, 10, 10, 10, 11, 11][d.setting(615)]))
for val in (0, 1, 2, 3, 4, 5, -1, -2, -5):
    d.call(0x603e94bd, d0=0, d1=2, a0=932, a1=val & 0xFFFFFFFF, frame=(0xA0, 12))
    time.sleep(0.3)
    key('down', 0.5); key('up', 0.5)
    print('932 = %+d (read back %s)' % (val, d.setting(932)))
    show('c-value-%+03d' % val)
# stock tint row in mode 3
page(3)
for k in range(3):
    key('down', 0.6)
for val in (0, 1, 2, 3, 4):
    d.call(0x603e94bd, d0=0, d1=2, a0=129, a1=val, frame=(0xA0, 12))
    time.sleep(0.3)
    key('down', 0.5); key('up', 0.5)
    print('stock mode 3 tint 129 = %d (read back %s)' % (val, d.setting(129)))
    show('c-stock-tint-%d' % val)
