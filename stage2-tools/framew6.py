"""stage 4, W6: how do the two new rows draw?  Sets the cursor (615) and one zone value (921) to several values with
the debug writer, refreshes the page with a key, and prints a signature (md5 of the band, bright-pixel count) of
the two bottom row bands each time; also saves the frames as PNG for the user to look at.

    python -I framew6.py <port> <token> <mode> [outdir]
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

port, tok, mode = int(sys.argv[1]), sys.argv[2], int(sys.argv[3])
outdir = sys.argv[4] if len(sys.argv) > 4 else os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'stage2-out', 'frames-w6')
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


def sigs(name):
    png = c.frame()
    open(os.path.join(outdir, name + '.png'), 'wb').write(png)
    im = Image.open(io.BytesIO(png)).convert('L')
    px = im.load()
    out = []
    for (a, b) in BANDS:
        h = hashlib.md5()
        n = 0
        xs = []
        for y in range(a, b + 1):
            for x in range(0, 900):
                v = px[x, y]
                h.update(bytes((v,)))
                if v > 170:
                    n += 1
                    xs.append(x)
        out.append('%s/%3d' % (h.hexdigest()[:4], n) if not xs else '%s/%3d x%d..%d' % (h.hexdigest()[:4], n, min(xs), max(xs)))
    return out


def write(sid, v):
    d.call(0x603e94bd, d0=0, d1=2, a0=sid, a1=v & 0xFFFFFFFF, frame=(0xA0, 12))
    time.sleep(0.3)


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
print('mode %d: %s' % (mode, gui()[:60]))
print('columns: ' + '  '.join('band %d (y %d..%d)' % (i + 1, a, b) for i, (a, b) in enumerate(BANDS)))
for cur in (0, 7, 14, 21, 29):
    write(615, cur)
    key('down', 0.5); key('up', 0.5)             # a cursor move refreshes the rows
    s = sigs('cursor-%02d' % cur)
    print('615 = %2d (615 read back %s, 921 = %s): %s' % (cur, d.setting(615), d.setting(921), '  '.join(s)))
for v in (0, 1, 2, 3, 4, 5, -1, -2, -3, -4, -5):
    write(921, v)
    key('down', 0.5); key('up', 0.5)
    s = sigs('zone0-%+03d' % v)
    print('921 = %+d (read back %s, 909 = %s): %s' % (v, d.setting(921), d.setting(909), '  '.join(s)))
print('frames saved to', outdir)
