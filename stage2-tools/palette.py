"""stage 4: which colours can the fill use?  Draws one block per colour index (a grid in the page's free area), then reads
each block's centre pixel from the frame.
    python -I palette.py <port> <token> <mode> <first> <count> [tag]
"""
import io
import os
import sys
import time

from PIL import Image

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'stage0-tools'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'cp2-tools'))
import omdbg

TBLP, TBL = 0x62c80000, 0x62c80010
port, tok, mode = int(sys.argv[1]), sys.argv[2], int(sys.argv[3])
first, count = int(sys.argv[4]), int(sys.argv[5])
tag = sys.argv[6] if len(sys.argv) > 6 else 'palette'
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
one('key:down'); one('key:up'); one('key:down'); one('key:up')
rects, pos = [], []
for k in range(count):
    col, row = k % 11, k // 11
    x, y = 130 + col * 68, 10 + row * 60
    rects.append((x, y, 50, 40, 0xff, first + k, 0xffff, 0, 0, 0xffff, 0xffff, 0))
    pos.append((x + 25, y + 20))
set_table(rects)
one('key:down')
png = c.frame()
out = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'stage2-out', 'frames-cpu', tag + '.png')
open(out, 'wb').write(png)
im = Image.open(io.BytesIO(png)).convert('RGB')
by = {}
for k, (x, y) in enumerate(pos):
    rgb = im.getpixel((x, y))
    by.setdefault(rgb, []).append(first + k)
    print('colour %3d -> %s' % (first + k, rgb))
print('distinct colours: %d' % len(by))
for rgb, ks in sorted(by.items(), key=lambda kv: kv[1][0]):
    print('   %s : %s' % (rgb, ks if len(ks) < 12 else '%d..%d' % (ks[0], ks[-1])))
one('key:up')
set_table([])
d.detach()
