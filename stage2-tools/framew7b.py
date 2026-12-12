"""stage 4: REAL dial detents on the stock-type rows (sharpness row 1, contrast row 2) and on the cursor row; frames
after each detent, contact sheets for viewing.   python -I framew7b.py <port> <token> <outdir-name>"""
import io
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


def v(i):
    x = d.setting(i)
    return x if isinstance(x, int) else None


def sheet(tiles, name):
    w, h = 480, 620
    s = Image.new('RGB', (w * len(tiles), h), (0, 0, 0))
    for i, (im, label) in enumerate(tiles):
        t = Image.new('RGB', (w, h), (40, 40, 60))
        t.paste(im.crop((0, 0, 480, 600)), (0, 20))
        ImageDraw.Draw(t).text((4, 3), label, fill=(255, 255, 0))
        s.paste(t, (w * i, 0))
    s.save(os.path.join(outdir, name + '.png'))


tiles = []
print('cursor on the value row; going to the top')
for k in range(4):
    key('up', 0.5)
key('down', 0.6)
tiles.append((shot('s-00'), 'sharpness row 903=%s' % v(903)))
for k in range(3):
    dial(1)
    tiles.append((shot('s-%02d' % (k + 1)), '903=%s' % v(903)))
print('903 after +1 x3:', v(903))
sheet(tiles, 'sheet-sharp')
