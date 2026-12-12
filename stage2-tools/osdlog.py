"""stage 4: the emulated OSD engine's execution log (its debug window at 0x8E000000): the commands of the last repaints.
    python -I osdlog.py <port> <token> <mode> "<act;...>" [count]
Each record: 16 words {n, source, nwords, result, words[0..8]}.  op 0x10 FILL, 0x20 COPY, 0x30 BITMAP, 0x40/41 LUT, 0x60 BITMAP2, 0xFF END.
"""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'stage0-tools'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'cp2-tools'))
import omdbg

port, tok, mode = int(sys.argv[1]), sys.argv[2], int(sys.argv[3])
acts = sys.argv[4].split(';')
count = int(sys.argv[5]) if len(sys.argv) > 5 else 400
DEBUG, EXEC_LOG, EXEC_TOTAL, EXEC_SLOTS = 0x8E000000, 0x1000, 0x2C, 256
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


_buf = [None]


def window():
    """the whole debug window in one read from its base (an MMIO read must start there)"""
    b = d.read(DEBUG, 0x5000)
    if not isinstance(b, bytes):
        raise RuntimeError('debug window read failed: %s' % str(b)[:120])
    _buf[0] = b
    return b


def total():
    b = _buf[0] if _buf[0] is not None and os.environ.get('NOREFRESH') else window()
    return int.from_bytes(b[EXEC_TOTAL:EXEC_TOTAL + 4], 'little')


def records(t0, t1):
    b = _buf[0]
    out = []
    for t in range(t0, t1):
        o = EXEC_LOG + (t % EXEC_SLOTS) * 64
        out.append((t, [int.from_bytes(b[o + 4 * i:o + 4 * i + 4], 'little') for i in range(16)]))
    return out


def dec(w):
    ws = w[4:4 + min(w[2], 9)]
    if not ws:
        return 'n=%d src=%08x result=%d (no words)' % (w[2], w[1], w[3])
    w0 = ws[0]
    op = w0 & 0xff
    if op == 0x10:
        a, dd = ws[2], ws[3]
        wd = ((ushr(dd, 11) & 0x7FF) | (ushr(w0, 17) & 1) << 11) + 1
        ht = ((dd & 0x7FF) | (ushr(w0, 16) & 1) << 11) + 1
        stride = ((ushr(dd, 23) & 0x1FF) | (ushr(w0, 20) & 1) << 9) << 7
        dst = ((ushr(w0, 24) & 7) << 29) | ushr(a, 3)
        return 'FILL color=%d dst=%08x.%d w=%d h=%d stride=%d%s' % (ws[1], dst, a & 7, wd, ht, stride, '' if w[3] == 0 else ' RESULT=%d' % w[3])
    if op == 0x30:
        dst = ((ushr(w0, 28) & 7) << 29) | ushr(ws[2], 3)
        return 'BITMAP src=%08x dst=%08x.%d depth=%d lut=%d scale=%x nw=%d%s' % (ws[1], dst, ws[2] & 7, ushr(w0, 8) & 7, 1 if w0 & 0x800 else 0, w0 & 0x6000, w[2], '' if w[3] == 0 else ' RESULT=%d' % w[3])
    if op == 0x20:
        return 'COPY nw=%d %s' % (w[2], ' '.join('%08x' % x for x in ws))
    if op in (0x40, 0x41):
        return 'LUT%s nw=%d' % ('_IDX' if op == 0x41 else '', w[2])
    if op == 0x60:
        return 'BITMAP2 nw=%d %s' % (w[2], ' '.join('%08x' % x for x in ws))
    if op == 0xff:
        return 'END'
    return 'op %02x nw=%d %s' % (op, w[2], ' '.join('%08x' % x for x in ws))


if gui() == '?':
    c.power(1); time.sleep(9); one('key:menu', 2.5)
try:
    print('exec total now: %d' % total())
except Exception as e:
    print('cannot read the debug window: %s' % str(e)[:200])
    d.detach(); raise SystemExit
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
    t0 = total()
    one(act)
    window()
    t1 = total()
    print('--- %s: %d commands (total %d)' % (act, t1 - t0, t1), flush=True)
    for t, w in records(t0, min(t1, t0 + count)):
        print('  %6d %s' % (t, dec(w)), flush=True)
    if t1 - t0 > count:
        print('  ... %d more' % (t1 - t0 - count))
d.detach()
