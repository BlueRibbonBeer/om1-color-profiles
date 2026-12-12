"""stage 4, W5 diagnostic: on the Color Profile page, walk down to the cursor and value rows and print, per row, the
row object's resolved id (+80), the flags (+116, +152) and the value list (+108), then the dial's edit calls (unfiltered).
    python -I diag_w5.py <port> <token> <mode> "<act;act;...>"
"""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'stage0-tools'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'cp2-tools'))
import omdbg

port, tok, mode = int(sys.argv[1]), sys.argv[2], int(sys.argv[3])
acts = sys.argv[4].split(';')
d = omdbg.Dbg(port, tok, 'e146')
c = omdbg.om.Client(port, tok)
EDIT = 0x60b7c5fa
PAGE = 0x6246cc90


def gui():
    s = c.status()
    if s.get('phase') != 'running':
        return 'PHASE %s %s' % (s.get('phase'), str(s.get('error'))[:160])
    return ((s.get('last') or {}).get('record') or {}).get('state_after') or '?'


def key(k, wait=0.7):
    c.key(k); time.sleep(wait); c.settle(max_s=3)


def dial(n, wait=0.9):
    c.dial('sub', n); time.sleep(wait); c.settle(max_s=3)


def row():
    part = d.u32s(PAGE + 72, 1)[0]
    w = d.u32s(part + 0x5c, 1)[0]
    rid = d.read(part + 80, 2)
    rid = int.from_bytes(rid, 'little') if isinstance(rid, bytes) else rid
    flags = d.u32s(part + 100, 15)
    lst = d.u32s(part + 108, 1)[0]
    vals = d.read(lst, 70) if 0x62000000 <= lst < 0x63000000 else b''
    hv = [int.from_bytes(vals[i:i + 2], 'little', signed=True) for i in range(0, len(vals) - 1, 2)] if vals else []
    return 'count %d index %d  id@+80 %s  +100.. %s  list@+108 0x%08x %s' % (
        w & 0xffff, w >> 16, rid, ' '.join('%08x' % (x & 0xffffffff) for x in flags[1:]), lst, hv[:12])


def hits():
    out = []
    for x in d.hits(300).get('hits') or []:
        g = x['regs']
        a1 = int(g['a1'], 16)
        out.append((int(g['d0'], 16) & 0xFFFF, int(g['d1'], 16) & 0xFFFF, int(g['d2'], 16) & 0xFFFF, a1 - (1 << 32) if a1 & 0x80000000 else a1))
    return out


if gui() == '?':
    c.power(1); time.sleep(9); key('menu', 2.5)
d.call(0x603e94bd, d0=0, d1=2, a0=111, a1=mode, frame=(0xA0, 12))
time.sleep(1.5)
for _ in range(4):
    for _ in range(6):
        g = gui()
        if 'DIRECT_PICTUREMODE' in g or 'MENU_DTL_SCP' in g or 'SS_MENU/' in g or 'SS_REC/' in g:
            key('menu', 1.8)
        else:
            break
    key('menu', 2.0)
    key('ok', 2.0)
    if 'DIRECT_PICTUREMODE' in gui():
        break
print('mode %d: %s' % (mode, gui()[:60]))
d.probe(pcs=[EDIT])
time.sleep(0.2)
d.hits(5)
for a in acts:
    d.hits(5)
    if a.startswith('key:'):
        key(a[4:], 0.6)
    elif a.startswith('sub:'):
        dial(int(a[4:]))
    elif a.startswith('main:'):
        c.dial('main', int(a[5:])); time.sleep(0.9); c.settle(max_s=3)
    print('%-9s %s' % (a, row()))
    print('          edits %s  615 = %s  921 = %s  909 = %s' % (hits(), d.setting(615), d.setting(921), d.setting(909)))
d.probe(pcs=[])
d.detach()
