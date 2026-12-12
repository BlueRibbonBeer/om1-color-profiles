"""stage 4: the command records the OSD library queues (0x61039659) during repaints with and without the probe's table.
    python -I osdrec.py <port> <token> <mode> "x1,y1,w,h,style,idx,colour;..." [max records]
"""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'stage0-tools'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'cp2-tools'))
import omdbg

TBLP, TBL = 0x62c80000, 0x62c80010
Q = 0x61039659
port, tok, mode = int(sys.argv[1]), sys.argv[2], int(sys.argv[3])
spec = sys.argv[4]
maxrec = int(sys.argv[5]) if len(sys.argv) > 5 else 400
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


def capture():
    d.probe(pcs=[Q])
    time.sleep(0.2)
    d.hits(5)
    one('key:down')
    hs = d.hits(2000).get('hits') or []
    d.probe(pcs=[])
    out = []
    for h in hs:
        a0 = int(h['regs']['a0'], 16) & 0xffffffff
        try:
            rec = d.read(a0, 48)
            out.append([int.from_bytes(rec[i:i + 4], 'little') for i in range(0, 48, 4)][:10])
        except Exception:
            out.append(None)
    one('key:up')
    return out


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
one('key:down'); one('key:up')
base = capture()
print('clean: %d records' % len(base))
rects = []
for m in spec.split(';'):
    if m:
        t = [int(v, 0) for v in m.split(',')]
        rects.append(tuple(t + [0xffff] * (8 - len(t))))
set_table(rects)
mine = capture()
print('with %d rects: %d records' % (len(rects), len(mine)))
set_table([])
n = len(mine) - len(base)
print('extra records: %d' % n)
for i in range(min(len(base), 14)):
    print('  clean[%2d] %s' % (i, ' '.join('%08x' % w for w in base[i])))
print('--- with table, first %d:' % (14 + n + 4))
for i in range(min(len(mine), 14 + n + 4)):
    print('  mine [%2d] %s' % (i, ' '.join('%08x' % w for w in mine[i])))
d.detach()
