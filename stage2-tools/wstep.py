"""stage 4: from a breakpoint, step instruction blocks forward on the picture mode page of one mode and report where the
program counter leaves the firmware (a wild jump).  A freshly started, blank instance is assumed.

    python -I wstep.py <port> <token> <mode> "<pre inputs>" "<traced inputs>" <pc> [block size] [max blocks]
Phase "block": after the breakpoint is hit, step blocks of N instructions and check the pc after each; prints how many
blocks ran before the pc left the firmware, then the pcs of the last blocks when the block size is 1.
"""
import os
import sys
import threading
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'stage0-tools'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'cp2-tools'))
import omdbg

port, tok, mode = int(sys.argv[1]), sys.argv[2], int(sys.argv[3])
pre, traced = sys.argv[4], sys.argv[5]
pc0 = int(sys.argv[6], 16)
blk = int(sys.argv[7]) if len(sys.argv) > 7 else 50
maxblk = int(sys.argv[8]) if len(sys.argv) > 8 else 20000
want = int(sys.argv[9], 0) if len(sys.argv) > 9 else None      # only the hit whose d0 equals this
LO, HI = 0x60000000, 0x62000000          # any loaded code; 0x8940 (the wild jump seen with an unknown item) is far below
d = omdbg.Dbg(port, tok, 'e146')
c = omdbg.om.Client(port, tok)


def gui():
    s = c.status()
    if s.get('phase') != 'running':
        return 'PHASE %s %s' % (s.get('phase'), str(s.get('error'))[:300])
    return ((s.get('last') or {}).get('record') or {}).get('state_after') or '?'


def one(cc, act):
    if act == 'enter':
        for _ in range(4):
            for _ in range(6):
                g = gui()
                if 'DIRECT_PICTUREMODE' in g or 'MENU_DTL_SCP' in g or 'SS_MENU/' in g or 'SS_REC/' in g:
                    one(cc, 'key:menu')
                else:
                    break
            one(cc, 'key:menu')
            one(cc, 'key:ok')
            if 'DIRECT_PICTUREMODE' in gui():
                break
        return
    if act.startswith('mode:'):
        cc.dbg({'op': 'call', 'fn': '0x603e94bd', 'regs': {'d0': 0, 'd1': 2, 'a0': 111, 'a1': int(act[5:])}, 'frame': [0xA0, 12]})
        time.sleep(1.2)
    elif act.startswith('key:'):
        cc.key(act[4:])
    elif act.startswith('sub:'):
        cc.dial('sub', int(act[4:]))
    elif act.startswith('main:'):
        cc.dial('main', int(act[5:]))
    then = time.sleep
    then(1.8)
    cc.settle(max_s=5)
    then(0.4)


if gui() == '?':
    c.power(1); time.sleep(9); one(c, 'key:menu')
d.call(0x603e94bd, d0=0, d1=2, a0=111, a1=mode, frame=(0xA0, 12))
time.sleep(1.5)
for _ in range(4):
    for _ in range(6):
        g = gui()
        if 'DIRECT_PICTUREMODE' in g or 'MENU_DTL_SCP' in g or 'SS_MENU/' in g or 'SS_REC/' in g:
            one(c, 'key:menu')
        else:
            break
    one(c, 'key:menu')
    one(c, 'key:ok')
    if 'DIRECT_PICTUREMODE' in gui():
        break
print('mode %d: %s  111 = %s' % (mode, gui(), d.setting(111)), flush=True)
for a in [x for x in pre.split(';') if x]:
    one(c, a)
d.detach()
d.probe(pcs=[], mem=[])
d.dbg({'op': 'break', 'pcs': [hex(pc0 - 0x10021020)]})
fin = [False]


def drive():
    cc = omdbg.om.Client(port, tok)
    for a in [x for x in traced.split(';') if x]:
        one(cc, a)
    fin[0] = True


threading.Thread(target=drive, daemon=True).start()
t0, hit = time.time(), False
while time.time() - t0 < 300 and not fin[0]:
    r = d.dbg({'op': 'cont', 'maxMs': 4000})
    if not r or r.get('stop') != 'break':
        st = d.dbg({'op': 'state'})
        if st.get('state') == 'halted':
            d.dbg({'op': 'resume'})
        continue
    if want is not None and int(r['regs']['d0'], 16) != want:
        continue
    hit = True
    break
if not hit:
    raise SystemExit('the breakpoint was not hit: %s' % gui())
print('hit 0x%08x: %s' % (pc0, str({k: r['regs'].get(k) for k in ('d0', 'd1', 'd2', 'd3', 'a0', 'a1', 'a2', 'a3')})), flush=True)
trail, n = [], 0
try:
    while n < maxblk:
        r = d.dbg({'op': 'step', 'n': blk})
        n += 1
        g = r.get('regs') or {}
        pc = int(g['pc'], 16) if g.get('pc') else None
        if pc is None:
            st = d.dbg({'op': 'state'})
            print('no pc after block %d: %s' % (n, str(st)[:400]))
            break
        if blk == 1 or n % 200 == 0:
            trail.append((n, pc, g.get('a0'), g.get('a1'), g.get('a2')))
        if not (LO <= pc < HI):
            print('LEFT THE FIRMWARE after %d blocks of %d: pc 0x%08x  %s' % (n, blk, pc, str({k: g.get(k) for k in ('d0', 'd1', 'd2', 'd3', 'a0', 'a1', 'a2', 'a3', 'sp')})))
            break
    else:
        print('still inside the firmware after %d blocks: pc 0x%08x' % (n, pc))
except Exception as e:
    print('session ended during block %d: %s' % (n + 1, str(e)[:400]))
for t in trail[-60:]:
    print('   block %6d  pc 0x%08x  a0=%s a1=%s a2=%s' % t)
print('end: %s' % gui()[:400])

# RESUME_AT_END: never leave the machine halted at a breakpoint
try:
    d.dbg({'op': 'break', 'pcs': []})
except Exception:
    pass
try:
    d.dbg({'op': 'resume'})
except Exception:
    pass
try:
    d.detach()
except Exception:
    pass
