"""stage 4: move the cursor on the picture mode page and print, after each step, a signature of each visible text band
in the left column (to tell whether a long row list scrolls or pages when the cursor moves).
    python -I framerows.py <port> <token> "<act;act;...>"
"""
import hashlib
import io
import sys
import time

from PIL import Image

sys.path.insert(0, __import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)), '..', 'cp2-tools'))
import om

port, tok = int(sys.argv[1]), sys.argv[2]
acts = sys.argv[3].split(';')
c = om.Client(port, tok)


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
    return im.size, out


def one(act):
    if act.startswith('key:'):
        c.key(act[4:])
    else:
        c.dial('sub' if act.startswith('sub:') else 'main', int(act.split(':')[1]))
    time.sleep(1.0)
    c.settle(max_s=3)


size, s = sig()
print('start      ', ' '.join(s))
for a in acts:
    if a:
        one(a)
    size, s = sig()
    print('%-10s' % a, ' '.join(s), '  state', ((c.status().get('last') or {}).get('record') or {}).get('state_after'))
