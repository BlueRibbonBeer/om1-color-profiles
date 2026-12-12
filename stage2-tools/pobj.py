"""stage 4: at each break on pc, dump N bytes at the object in a register (default a0) and the registers.
    python -I pobj.py <port> <token> <mode> "<act;...>" <hits> <bytes> <pc> [reg]
"""
import os
import sys
import threading
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'stage0-tools'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'cp2-tools'))
import omdbg

port, tok, mode = int(sys.argv[1]), sys.argv[2], int(sys.argv[3])
acts = sys.argv[4].split(';')
MAXHITS, nbytes = int(sys.argv[5]), int(sys.argv[6])
PC = int(sys.argv[7], 0)
REG = sys.argv[8] if len(sys.argv) > 8 else 'a0'
d = omdbg.Dbg(port, tok, 'e146')
c = omdbg.om.Client(port, tok)


def gui():
    s = c.status()
    if s.get('phase') != 'running':
        return 'PHASE %s %s' % (s.get('phase'), str(s.get('error'))[:200])
    return ((s.get('last') or {}).get('record') or {}).get('state_after') or '?'


def one(act, wait=1.2):
    if act.startswith('key:'):
        c.key(act[4:]); time.sleep(wait)
    elif act.startswith('sub:'):
        c.dial('sub', int(act[4:])); time.sleep(1.2)
    elif act.startswith('main:'):
        c.dial('main', int(act[5:])); time.sleep(1.2)
    c.settle(max_s=4)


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
hits = [0]
done = threading.Event()


def drive():
    cc = omdbg.om.Client(port, tok)
    for a in acts:
        if done.is_set():
            break
        if a.startswith('key:'):
            cc.key(a[4:]); time.sleep(1.2)
        elif a.startswith('sub:'):
            cc.dial('sub', int(a[4:])); time.sleep(1.2)
        elif a.startswith('main:'):
            cc.dial('main', int(a[5:])); time.sleep(1.2)


d.dbg({'op': 'break', 'pcs': [hex(PC)]})
th = threading.Thread(target=drive, daemon=True)
th.start()
t0 = time.time()
while time.time() - t0 < 150 and hits[0] < MAXHITS and not done.is_set():
    r = d.dbg({'op': 'cont', 'maxMs': 3000})
    if r and r.get('stop') == 'break':
        hits[0] += 1
        g = r['regs']
        obj = int(g[REG], 16) & 0xffffffff
        print('--- hit %d at %08x  d0=%08x d1=%08x d2=%08x d3=%08x a0=%08x a1=%08x a2=%08x a3=%08x sp=%08x' % (
            hits[0], int(g['pc'], 16), *(int(g[k], 16) & 0xffffffff for k in ('d0', 'd1', 'd2', 'd3', 'a0', 'a1', 'a2', 'a3')), int(g['sp'], 16)), flush=True)
        try:
            b = d.read(obj, nbytes)
            ws = [int.from_bytes(b[i:i + 4], 'little') for i in range(0, len(b) - 3, 4)]
            hs = [int.from_bytes(b[i:i + 2], 'little') for i in range(0, len(b) - 1, 2)]
            print('    %s=%08x u32: %s' % (REG, obj, ' '.join('%08x' % w for w in ws)))
            print('    u16: %s' % ' '.join('%04x' % w for w in hs))
            print('    bytes: %s' % b.hex(' '))
            for k in range(0, min(len(ws), 4)):
                try:
                    p = ws[k]
                    if 0x60000000 <= p < 0x64000000:
                        bb = d.read(p, 24)
                        print('    -> [+%d] %08x: %s' % (4 * k, p, bb.hex(' ', 4)))
                except Exception as e:
                    print('    -> [+%d] %08x: unreadable' % (4 * k, p))
        except Exception as e:
            print('    (read failed: %s)' % str(e)[:80])
    else:
        st = d.dbg({'op': 'state'})
        if st.get('state') == 'halted':
            d.dbg({'op': 'resume'})
done.set()
d.dbg({'op': 'break', 'pcs': []})
try:
    d.dbg({'op': 'resume'})
except Exception:
    pass
time.sleep(0.5)
try:
    c.settle(max_s=4)
except Exception:
    pass
print('after: %s' % gui()[:60])
d.detach()
