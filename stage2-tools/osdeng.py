"""stage 4: the last N commands the emulated OSD engine executed (its debug window), decoded.
    python -I osdeng.py <port> <token> <mode> "<act;...>" [N]
"""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'stage0-tools'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'cp2-tools'))
import omdbg

DEBUG, EXEC_LOG, EXEC_SLOTS, WIN = 0x8E000000, 0x1000, 256, 0x5000
port, tok, mode = int(sys.argv[1]), sys.argv[2], int(sys.argv[3])
acts = sys.argv[4].split(';')
N = int(sys.argv[5]) if len(sys.argv) > 5 else 60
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


def window():
    b = d.read(DEBUG, WIN)
    w = [int.from_bytes(b[i:i + 4], 'little') for i in range(0, 0x40, 4)]
    return b, w


def ushr(v, n):
    return (v & 0xffffffff) >> n


def dec(w):
    ws = w[4:4 + min(w[2], 9)]
    if not ws:
        return 'src=%08x n=%d res=%d (no words)' % (w[1], w[2], w[3])
    w0, op = ws[0], ws[0] & 0xff
    r = '' if w[3] == 0 else ' ERROR=%d' % w[3]
    if op == 0x10:
        a, dd = ws[2], ws[3]
        wd = ((ushr(dd, 11) & 0x7FF) | (ushr(w0, 17) & 1) << 11) + 1
        ht = ((dd & 0x7FF) | (ushr(w0, 16) & 1) << 11) + 1
        stride = ((ushr(dd, 23) & 0x1FF) | (ushr(w0, 20) & 1) << 9) << 7
        dst = ((ushr(w0, 24) & 7) << 29) | ushr(a, 3)
        return 'FILL color=%d dst=%08x w=%d h=%d stride=%d%s' % (ws[1], dst, wd, ht, stride, r)
    if op == 0x30:
        dst = ((ushr(w0, 28) & 7) << 29) | ushr(ws[2], 3)
        return 'BITMAP src=%08x dst=%08x depth=%d lut=%d scale=%x nw=%d%s' % (ws[1], dst, ushr(w0, 8) & 7, 1 if w0 & 0x800 else 0, w0 & 0x6000, w[2], r)
    if op == 0x20:
        return 'COPY nw=%d %s%s' % (w[2], ' '.join('%08x' % x for x in ws), r)
    if op in (0x40, 0x41):
        return 'LUT nw=%d%s' % (w[2], r)
    if op == 0xff:
        return 'END'
    return 'op %02x nw=%d %s%s' % (op, w[2], ' '.join('%08x' % x for x in ws), r)


if gui() == '?':
    c.power(1); time.sleep(9); one('key:menu', 2.5)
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
for act in acts:
    b, w = window()
    t0 = w[10]
    one(act)
    b, w = window()
    t1 = w[10]
    print('--- %s: total %d -> %d (%d commands); executed %d; fifo words %d; errors at 0x08: %d' % (
        act, t0, t1, t1 - t0, w[6], w[7], w[2]), flush=True)
    for t in range(max(t0, t1 - N), t1):
        o = EXEC_LOG + (t % EXEC_SLOTS) * 64
        rec = [int.from_bytes(b[o + 4 * i:o + 4 * i + 4], 'little') for i in range(16)]
        print('  %7d src=%08x %s' % (t, rec[1], dec(rec)), flush=True)
d.detach()
