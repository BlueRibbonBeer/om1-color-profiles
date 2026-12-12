"""Trace the picture-mode refresh with breakpoints on a live instance (stage 0).

Breakpoints: the refresh caller's entry, the refresh function's entry and its switch, and both dispatchers' indirect
calls and returns (A: the refresh's reader; B: the caller's writer of the effective settings).  The page is opened
first; then an input is posted in a thread and each debug stop's registers are recorded as the session goes on.  The
breakpoints are cleared at the end (detach) and the dial is turned back.

    python -I btrace.py <port> <token> <e146|e147> "<pre inputs>" "<traced input>" "<restore input>"
    inputs: key:<id> | sub:<n> | main:<n> | wait:<s>   (";"-separated; "" for none)
"""
import json
import sys
import threading
import time

sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import omdbg

ADDR = {
    'e146': dict(caller=0x603f6818, refresh=0x603f60a8, switch=0x603f6106, Adisp=0x603e94b8, Aret=0x603e94ba, Bdisp=0x603e94d3, Bret=0x603e94d5,
                 TAB_A=0x605aa97c, TAB_B=0x605aa994),
    'e147': dict(caller=0x604040ff, refresh=0x604032a4, switch=0x60403326, Adisp=0x603f3500, Aret=0x603f3502, Bdisp=0x603f351b, Bret=0x603f351e,
                 TAB_A=0x605bc548, TAB_B=0x605bc560),
}


def reg(r, k):
    v = r.get(k)
    return int(v, 16) if isinstance(v, str) else (v or 0)


def one(c, act):
    if act.startswith('key:'):
        c.key(act[4:])
    elif act.startswith('sub:'):
        c.dial('sub', int(act[4:]))
    elif act.startswith('main:'):
        c.dial('main', int(act[5:]))
    elif act.startswith('wait:'):
        time.sleep(float(act[5:]))
    c.settle(max_s=6.0)
    time.sleep(0.4)


def main():
    port, token, body = int(sys.argv[1]), sys.argv[2], sys.argv[3]
    pre, traced, restore = sys.argv[4], sys.argv[5], sys.argv[6]
    A = ADDR[body]
    names = {A['caller']: 'caller', A['refresh']: 'refresh', A['switch']: 'switch', A['Adisp']: 'A-dispatch', A['Aret']: 'A-return',
             A['Bdisp']: 'B-dispatch', A['Bret']: 'B-return'}
    d = omdbg.Dbg(port, token, body)
    c = omdbg.om.Client(port, token)
    print('start:', json.dumps(d.state()))
    for act in [a for a in pre.split(';') if a]:
        one(c, act)
        print('  after %-10s %s' % (act, d.state()['gui']))
    print('break:', d.dbg({'op': 'break', 'pcs': [hex(p) for p in names]}))
    log = []
    fin = [False]

    def drive():
        cc = omdbg.om.Client(port, token)
        for act in [a for a in traced.split(';') if a]:
            one(cc, act)
        fin[0] = True
    threading.Thread(target=drive, daemon=True).start()
    t0, n = time.time(), 0
    while time.time() - t0 < 300:
        r = d.dbg({'op': 'cont', 'maxMs': 4000})
        n += 1
        if r.get('ok') is False:
            log.append('cont error: %s' % json.dumps(r)[:300])
            break
        if not r or r.get('stop') != 'break':        # the continue ran out of wall time: the session is halted at a tick boundary
            st = d.dbg({'op': 'state'})
            if st.get('state') == 'halted':
                d.dbg({'op': 'resume'})
            if fin[0]:
                break
            time.sleep(0.2)
            continue
        regs = r['regs']
        pc = reg(regs, 'pc')
        kind = names.get(pc)
        if kind == 'A-dispatch':
            a0, a1, d0, d1 = reg(regs, 'a0'), reg(regs, 'a1'), reg(regs, 'd0'), reg(regs, 'd1')
            log.append('A  src=%-3d part=%d id=%-5d handler=0x%08x' % ((a0 - A['TAB_A']) // 12, d1 >> 2, d0 & 0xFFFF, a1))
        elif kind == 'A-return':
            if log and log[-1].startswith('A '):
                log[-1] += '   -> 0x%08x (%d)' % (reg(regs, 'd0'), reg(regs, 'd0') & 0xFFFF)
            else:
                log.append('   A-return (caller outside the traced functions): d0=0x%08x' % reg(regs, 'd0'))
        elif kind == 'B-dispatch':
            a0, a2, d0, d1 = reg(regs, 'a0'), reg(regs, 'a2'), reg(regs, 'd0'), reg(regs, 'd1')
            log.append('B  src=%-3d part=%d id=%-5d value=%-6d handler=0x%08x' % ((a0 - A['TAB_B']) // 12, (d1 >> 2), d0 & 0xFFFF, reg(regs, 'a1'), a2))
        elif kind == 'caller':
            log.append('== caller(d0=0x%x, d1=0x%x)' % (reg(regs, 'd0'), reg(regs, 'd1')))
        elif kind == 'refresh':
            log.append('== refresh(d0=0x%x = source %d, d1=0x%x = picture-mode value %d)' % (reg(regs, 'd0'), reg(regs, 'd0') & 0xFF, reg(regs, 'd1'), reg(regs, 'd1')))
        elif kind == 'switch':
            log.append('   switch -> case 0x%08x' % reg(regs, 'a0'))
        elif kind is None:
            log.append('   other stop pc=0x%08x d0=0x%x' % (pc, reg(regs, 'd0')))
        if n > 2500:
            break
    print('detach:', d.detach())
    time.sleep(1.0)
    print('%d cont calls, %d log lines; state %s' % (n, len(log), d.state()['gui']))
    for ln in log:
        print(ln)
    for act in [a for a in restore.split(';') if a]:
        one(c, act)
    time.sleep(1.0)
    print('after restore: %s  settings %s' % (d.state()['gui'], d.settings([111])))


if __name__ == '__main__':
    main()
