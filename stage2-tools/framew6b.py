"""stage 4, W6: turn the dial on the cursor row and on the value row and print the row bands' signatures after each
detent (does the display follow the value?).  Also the stock B&W-tint row of mode 3 for comparison.
    python -I framew6b.py <port> <token>
"""
import hashlib
import io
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
BANDS = ((98, 132), (172, 206), (246, 280), (320, 354), (394, 428), (469, 489))


def gui():
    s = c.status()
    if s.get('phase') != 'running':
        return 'PHASE %s %s' % (s.get('phase'), str(s.get('error'))[:160])
    return ((s.get('last') or {}).get('record') or {}).get('state_after') or '?'


def key(k, wait=0.7):
    c.key(k); time.sleep(wait); c.settle(max_s=3)


def dial(n):
    c.dial('sub', n); time.sleep(0.9); c.settle(max_s=3)


def sigs(name):
    png = c.frame()
    open(os.path.join(outdir, name + '.png'), 'wb').write(png)
    im = Image.open(io.BytesIO(png)).convert('RGB')
    px = im.load()
    out = []
    for (a, b) in BANDS:
        h = hashlib.md5()
        n = 0
        xs = []
        for y in range(a, b + 1):
            for x in range(0, 900):
                r, g, bl = px[x, y]
                h.update(bytes((r, g, bl)))
                if (r + g + bl) // 3 > 170:
                    n += 1
                    xs.append(x)
        out.append('%s/%3d' % (h.hexdigest()[:4], n) if not xs else '%s/%3d x%d..%d' % (h.hexdigest()[:4], n, min(xs), max(xs)))
    return out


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


def v(i):
    x = d.setting(i)
    return x if isinstance(x, int) else None


if gui() == '?':
    c.power(1); time.sleep(9); key('menu', 2.5)
page(54)
print('mode 54: %s   bands: %s' % (gui()[:40], '  '.join(sigs('w6-enter'))))
for k in range(3):
    key('down', 0.6)
print('on the cursor row (615 = %s): %s' % (v(615), '  '.join(sigs('w6-cursor-row'))))
for k in range(6):
    dial(1)
    print('   dial +1 -> 615 = %s: %s' % (v(615), '  '.join(sigs('w6-cursor-%d' % k))))
key('down', 0.6)
print('on the value row (615 = %s, 921 = %s): %s' % (v(615), v(921), '  '.join(sigs('w6-value-row'))))
for k in range(7):
    dial(-1)
    print('   dial -1 -> 921 = %s: %s' % (v(921), '  '.join(sigs('w6-value-%d' % k))))
# the stock B&W tint row of mode 3 for comparison
page(3)
for k in range(3):
    key('down', 0.6)
print('mode 3 on the B&W tint row (129 = %s): %s' % (v(129), '  '.join(sigs('stock-tint-row'))))
for k in range(3):
    dial(-1)
    print('   dial -1 -> 129 = %s: %s' % (v(129), '  '.join(sigs('stock-tint-%d' % k))))
