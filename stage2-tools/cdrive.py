"""stage 4 (CPU wheel), probe C2 driver: write a rectangle table into the probe's RAM window, repaint, save frames.

    python -I cdrive.py <port> <token> <mode> <outdir> <spec> [<spec> ...]
spec = name:R(...)[;R(...)]*      R(x1,y1,width,height,style,index,colour,O+24,O+16,O+22)   (colour 0xffff: the layer's own;
                                     O+24 0: the stock 1; O+16 / O+22 0xffff: kept)
                                     or  name:none   (draw nothing)
A freshly started, blank instance is assumed; the page of <mode> is opened once, then each spec is written and the
page repainted with key:down / key:up (alternating) and saved as <outdir>/<name>.png.  The probe counts rejections
through the OSD error printer (0x6103bc3f): reported per spec.
"""
import io
import os
import re
import sys
import time

from PIL import Image

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'stage0-tools'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'cp2-tools'))
import omdbg

TBLP, COUNT, TBL = 0x62c80000, 0x62c80004, 0x62c80010
port, tok, mode = int(sys.argv[1]), sys.argv[2], int(sys.argv[3])
outdir = sys.argv[4]
specs = sys.argv[5:]
os.makedirs(outdir, exist_ok=True)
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
    elif act.startswith('main:'):
        c.dial('main', int(act[5:])); time.sleep(1.0)
    c.settle(max_s=4)


def set_table(rects):
    if not rects:
        d.write(TBLP, ((0).to_bytes(4, 'little') * 2).hex())
        return
    data = b''.join(int(v & 0xffff).to_bytes(2, 'little') for r in rects for v in r)
    d.write(TBL, data.hex())
    d.write(TBLP, ((TBL).to_bytes(4, 'little') + len(rects).to_bytes(4, 'little')).hex())


REF = [None]


def sig(png):
    """difference against the first frame of the run (the clean page): pixel count and bounding box"""
    im = Image.open(io.BytesIO(png)).convert('RGB')
    if REF[0] is None:
        REF[0] = im.copy()
        return 0, None
    a, b = REF[0].load(), im.load()
    n = 0
    box = None
    for y in range(0, 600):
        for x in range(0, 900):
            if a[x, y] != b[x, y]:
                n += 1
                box = (x, y, x, y) if box is None else (min(box[0], x), min(box[1], y), max(box[2], x), max(box[3], y))
    return n, box


if gui() == '?':
    c.power(1); time.sleep(9); one('key:menu', 2.5)
d.write(TBLP, ((0).to_bytes(4, 'little') * 2).hex())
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
toggle = ['key:up']
for i, spec in enumerate(specs):
    name, _, body = spec.partition(':')
    rects = []
    if body != 'none':
        for m in re.findall(r'R\(([^)]*)\)', body):
            t = [int(v, 0) for v in m.split(',')]
            rects.append(tuple(t + [0xffff, 0, 0, 0xffff, 0xffff, 0][len(t) - 6:]))
    set_table(rects)
    toggle[0] = 'key:down' if toggle[0] == 'key:up' else 'key:up'
    act = toggle[0]
    d.probe(pcs=[0x6103bc3f, 0x610eaf3f, 0x60b14253, 0x6103dd39])
    time.sleep(0.2)
    d.hits(5)
    one('key:down')                       # the cursor on the same row for every frame
    hs = d.hits(2000).get('hits') or []
    cnt = {}
    for h in hs:
        p = int(h['pc'], 16) + 0x10021020
        cnt[p] = cnt.get(p, 0) + 1
    d.probe(pcs=[])
    png = c.frame()
    act = 'key:down'
    open(os.path.join(outdir, name + '.png'), 'wb').write(png)
    n, box = sig(png)
    one('key:up')
    print('%-12s %2d rects  %s  errors=%d apicalls=%d wrap=%d prim=%d diff=%d box=%s  %s' % (
        name, len(rects), act, cnt.get(0x6103bc3f, 0), cnt.get(0x610eaf3f, 0), cnt.get(0x60b14253, 0), cnt.get(0x6103dd39, 0), n, box, gui()[:36]), flush=True)
d.write(TBLP, ((0).to_bytes(4, 'little') * 2).hex())
d.detach()
