"""stage 4: one rectangle per run with a given O+24 word; for each: the engine's FILL commands of that repaint (decoded
from its debug window), the frame pixel at the rectangle's centre, and whether OSD plane memory changed.
    python -I matrix.py <port> <token> <mode> <o24>[,<o24>...] [x,y,w,h]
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

TBLP, TBL = 0x62c80000, 0x62c80010
DEBUG, EXEC_LOG, EXEC_SLOTS, WIN = 0x8E000000, 0x1000, 256, 0x5000
port, tok, mode = int(sys.argv[1]), sys.argv[2], int(sys.argv[3])
vals = [int(v, 0) for v in sys.argv[4].split(',')]
geo = [int(v, 0) for v in sys.argv[5].split(',')] if len(sys.argv) > 5 else [300, 100, 100, 150]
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


def window():
    b = d.read(DEBUG, WIN)
    w = [int.from_bytes(b[i:i + 4], 'little') for i in range(0, 0x40, 4)]
    return b, w


def ushr(v, n):
    return (v & 0xffffffff) >> n


def dec(rec):
    ws = rec[4:4 + min(rec[2], 9)]
    if not ws:
        return None
    w0, op = ws[0], ws[0] & 0xff
    if op == 0x10:
        a, dd = ws[2], ws[3]
        wd = ((ushr(dd, 11) & 0x7FF) | (ushr(w0, 17) & 1) << 11) + 1
        ht = ((dd & 0x7FF) | (ushr(w0, 16) & 1) << 11) + 1
        dst = ((ushr(w0, 24) & 7) << 29) | ushr(a, 3)
        return 'FILL', 'color=%d dst=%08x w=%d h=%d%s' % (ws[1], dst, wd, ht, '' if rec[3] == 0 else ' ERROR=%d' % rec[3])
    return ('BITMAP' if op == 0x30 else 'COPY' if op == 0x20 else 'LUT' if op in (0x40, 0x41) else 'END' if op == 0xff else 'op%02x' % op), ''


def blocks():
    out = {}
    a = 0xB7400000
    while a < 0xB8000000:
        b = d.read(a, 0x40000)
        out[a] = b if isinstance(b, bytes) else None
        a += 0x40000
    return out


def pixel(png, x, y):
    return Image.open(io.BytesIO(png)).convert('RGB').getpixel((x, y))


if gui() == '?':
    c.power(1); time.sleep(9); one('key:menu', 2.5)
set_table([])
d.call(0x603e94bd, d0=0, d1=2, a0=111, a1=mode, frame=(0xA0, 12))
time.sleep(1.5)
for _ in range(6):
    g = gui()
    if 'DIRECT_PICTUREMODE' in g or 'MENU_DTL_SCP' in g or 'SS_MENU/' in g or 'SS_MENU/' in g or 'SS_REC/' in g:
        one('key:menu', 1.8)
    else:
        break
one('key:menu', 2.0); one('key:ok', 2.0)
print('page: %s' % gui()[:60], flush=True)
one('key:down'); one('key:up'); one('key:down'); one('key:up')
cx, cy = geo[0] + geo[2] // 2, geo[1] + geo[3] // 2
# reference: clean repaint on the same cursor state
one('key:down')
png0 = c.frame(); ref = blocks(); one('key:up')
print('clean pixel %s' % (pixel(png0, cx, cy),))
for v in vals:
    set_table([tuple(geo + [int(os.environ.get('STYLE', '0xff'), 0), int(os.environ.get('IDX', '1'), 0), int(os.environ.get('COLOUR', '0xffff'), 0), 0, v, int(os.environ.get('O16', '0xffff'), 0), int(os.environ.get('O22', '0xffff'), 0), 0])])
    b, w = window(); t0 = w[10]
    one('key:down')
    b, w = window(); t1 = w[10]
    fills = []
    for t in range(t0, t1):
        o = EXEC_LOG + (t % EXEC_SLOTS) * 64
        rec = [int.from_bytes(b[o + 4 * i:o + 4 * i + 4], 'little') for i in range(16)]
        r = dec(rec)
        if r is None:
            continue
        k, s = r
        if k == 'FILL':
            fills.append(s)
    png = c.frame()
    cur = blocks()
    ch = [x for x in ref if ref[x] != cur[x] and x != 0xb7280000]
    trans = {}
    for x in ch[:4]:
        for i in range(len(ref[x])):
            if ref[x][i] != cur[x][i]:
                trans[(ref[x][i], cur[x][i])] = trans.get((ref[x][i], cur[x][i]), 0) + 1
    print('%s O+24=%#07x: pixel %s; plane blocks changed %s; %s' % (os.environ.get('TAG', ''), v, pixel(png, cx, cy), ' '.join('%08x' % x for x in ch), sorted(trans.items(), key=lambda kv: -kv[1])[:5]), flush=True)
    for f in fills:
        if 'color=31' not in f:
            print('      ' + f)
    one('key:up')
set_table([])
d.detach()
