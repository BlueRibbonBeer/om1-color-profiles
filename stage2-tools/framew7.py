"""stage 4, W7: REAL dial detents on the cursor row and on the value row; a frame after each detent, then contact
sheets of the page (left column + bottom slider) for viewing.
    python -I framew7.py <port> <token> <outdir-name>
"""
import os
import sys
import time

from PIL import Image, ImageDraw

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'stage0-tools'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'cp2-tools'))
import omdbg

port, tok = int(sys.argv[1]), sys.argv[2]
outdir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'stage2-out', sys.argv[3])
os.makedirs(outdir, exist_ok=True)
d = omdbg.Dbg(port, tok, 'e146')
c = omdbg.om.Client(port, tok)
ZTAB = [0, 0, 0, 1, 1, 2, 2, 2, 3, 3, 4, 4, 4, 5, 5, 6, 6, 6, 7, 7, 8, 8, 8, 9, 9, 10, 10, 10, 11, 11]


def gui():
    s = c.status()
    if s.get('phase') != 'running':
        return 'PHASE %s %s' % (s.get('phase'), str(s.get('error'))[:160])
    return ((s.get('last') or {}).get('record') or {}).get('state_after') or '?'


def key(k, wait=0.7):
    c.key(k); time.sleep(wait); c.settle(max_s=3)


def dial(n):
    c.dial('sub', n); time.sleep(0.9); c.settle(max_s=3)


def shot(name):
    png = c.frame()
    open(os.path.join(outdir, name + '.png'), 'wb').write(png)
    return Image.open(io.BytesIO(png)).convert('RGB')


import io


def v(i):
    x = d.setting(i)
    return x if isinstance(x, int) else None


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


def sheet(tiles, name):
    w, h = 480, 620
    s = Image.new('RGB', (w * len(tiles), h), (0, 0, 0))
    for i, (im, label) in enumerate(tiles):
        t = Image.new('RGB', (w, h), (40, 40, 60))
        t.paste(im.crop((0, 0, 480, 600)), (0, 20))
        ImageDraw.Draw(t).text((4, 3), label, fill=(255, 255, 0))
        s.paste(t, (w * i, 0))
    s.save(os.path.join(outdir, name + '.png'))


if gui() == '?':
    c.power(1); time.sleep(9); key('menu', 2.5)
page(54)
tiles = [(shot('v-00'), 'enter')]
key('down', 0.6); key('down', 0.6); key('down', 0.6); key('down', 0.6)
print('on the value row: 615 = %d zone %d, 921 = %s' % (v(615), ZTAB[v(615)], v(921 + ZTAB[v(615)])))
tiles.append((shot('v-01'), 'value row, %s' % v(921 + ZTAB[v(615)])))
for k in range(12):
    dial(1)
    zid = 921 + ZTAB[v(615)]
    print('   dial +1 -> %d = %s' % (zid, v(zid)))
    tiles.append((shot('v-%02d' % (k + 2)), '%d = %s' % (zid, v(zid))))
sheet(tiles[:6], 'sheet-value-a')
sheet(tiles[6:], 'sheet-value-b')
