"""What the refresh and its caller write for one picture mode on a given build (E146).

    python -I trace_mode.py <port> <token> <mode value> [--fresh]
Prints each B (writer) call: the setting and the value; and each A (reader) call.
"""
import os, sys, threading, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'stage0-tools'))
import verify_a as V
import omdbg

A_DISP, A_RET, B_DISP = 0x603e94b8, 0x603e94ba, 0x603e94d3
REFRESH, SWITCH = 0x603f60a8, 0x603f6106
TA, TB = 0x605aa97c, 0x605aa994

port, tok, v = int(sys.argv[1]), sys.argv[2], int(sys.argv[3])
a = V.Inst(port, tok)
if not a.wait() or not a.goto_pm():
    print('not on the Picture Mode page: %s' % (a.state(),)); sys.exit(1)
print('select mode %d: dial %s (before: 111=%d)' % (v, a.select(v), a.d.setting(111)))
d = a.d
print('break:', d.dbg({'op': 'break', 'pcs': [hex(p) for p in (REFRESH, SWITCH, A_DISP, A_RET, B_DISP)]}).get('ok'))
log, pending, fin = [], [None], [False]


def drive():
    time.sleep(0.5)
    a.dial_prev = a.select(v if a.d.setting(111) != v else (v + 0))
    fin[0] = True


def g(r, k):
    x = r.get(k)
    return int(x, 16) if isinstance(x, str) else (x or 0)


threading.Thread(target=drive, daemon=True).start()
t0, n = time.time(), 0
while time.time() - t0 < 120:
    r = d.dbg({'op': 'cont', 'maxMs': 4000}); n += 1
    if not r or r.get('stop') != 'break':
        st = d.dbg({'op': 'state'})
        if st.get('state') == 'halted': d.dbg({'op': 'resume'})
        if fin[0]: break
        time.sleep(0.2); continue
    regs = r['regs']; pc = g(regs, 'pc')
    if pc == REFRESH:
        log.append('== refresh(source %d, mode %d)' % (g(regs, 'd0') & 0xFF, g(regs, 'd1')))
    elif pc == SWITCH:
        log.append('   switch -> 0x%08x' % g(regs, 'a0'))
    elif pc == A_DISP:
        pending[0] = 'A  read %-6d' % (g(regs, 'd0') & 0xFFFF)
    elif pc == A_RET:
        if pending[0]:
            log.append(pending[0] + ' -> %d' % (g(regs, 'd0') if g(regs, 'd0') < 0x80000000 else g(regs, 'd0') - 0x100000000))
            pending[0] = None
    elif pc == B_DISP:
        val = g(regs, 'a1')
        log.append('B  write %-6d := %d' % (g(regs, 'd0') & 0xFFFF, val if val < 0x80000000 else val - 0x100000000))
print('detach:', d.detach()); time.sleep(0.8)
for ln in log: print(ln)
names = {int(x): y for x, y in (l.split() for l in open('stage0-tools/names-e146.tsv') if len(l.split()) == 2)}
print('settings after: 111=%d 105=%d 130=%d 131=%d' % (d.setting(111), d.setting(105), d.setting(130), d.setting(131)))
