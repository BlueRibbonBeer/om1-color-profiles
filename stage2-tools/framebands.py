"""stage 4: fetch the emulator's current frame and list the horizontal bands of bright (text) pixels in a column strip,
to tell how many rows a page draws on screen without looking at the picture.
    python -I framebands.py <port> <token> [x0 x1 [y0 y1]]
"""
import io
import sys

from PIL import Image

sys.path.insert(0, __import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)), '..', 'cp2-tools'))
import om

port, tok = int(sys.argv[1]), sys.argv[2]
x0, x1 = (int(sys.argv[3]), int(sys.argv[4])) if len(sys.argv) > 4 else (0, 330)
y0, y1 = (int(sys.argv[5]), int(sys.argv[6])) if len(sys.argv) > 6 else (0, 100000)
c = om.Client(port, tok)
png = c.frame()
im = Image.open(io.BytesIO(png)).convert('L')
W, H = im.size
y1 = min(y1, H)
print('frame %dx%d, strip x %d..%d' % (W, H, x0, x1))
px = im.load()
rows = []
for y in range(y0, y1):
    n = sum(1 for x in range(x0, min(x1, W)) if px[x, y] > 170)
    rows.append(n)
bands, cur = [], None
for y, n in enumerate(rows):
    if n >= 3:
        if cur is None:
            cur = [y + y0, y + y0, n]
        else:
            cur[1] = y + y0
            cur[2] = max(cur[2], n)
    else:
        if cur is not None and y + y0 - cur[1] >= 2:
            bands.append(tuple(cur))
            cur = None
if cur is not None:
    bands.append(tuple(cur))
for b in bands:
    print('   band y %3d..%3d (h %2d, max bright px/row %d)' % (b[0], b[1], b[1] - b[0] + 1, b[2]))
print('%d bands' % len(bands))
