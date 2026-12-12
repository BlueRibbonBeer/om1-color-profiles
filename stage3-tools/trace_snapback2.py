"""Careful timing experiment for the snap-back, single process, no probes (speed).

    python -I trace_snapback2.py <port> <token>

Seeds CP1=2s CP2=6s CP3=7s, walks 54 -> 55 -> 56 -> 57 one detent at a time with long
settles, and samples (111, flag, pid, zones) at 1 s / 3 s / 8 s after each detent to catch
any late GUI reconciliation.  Dumps the full status record in and out of the preset.
"""
import json
import sys
import time

sys.path.insert(0, '../stage0-tools')
sys.path.insert(0, '../stage1-tools')
sys.path.insert(0, '.')
import omdbg
import verify_fix6 as F   # FLAG auto-parsed from hook_a2.dis.txt

WRITER = 0x603e94bd
SETS = {1: list(range(921, 933)), 2: list(range(933, 945)), 3: list(range(945, 957))}
SEED = {1: 2, 2: 6, 3: 7}


def lo16(v):
    return v & 0xFFFF if isinstance(v, int) else v


def main(argv):
    port, tok = int(argv[0]), argv[1]
    a = F.Inst(port, tok)
    d, c = a.d, a.c
    if not a.wait():
        print('not up'); return 1
    if not a.goto_pm():
        print('no PM page: %s' % (a.state(),)); return 1

    for k, ss in SETS.items():
        for s in ss:
            d.call(WRITER, d0=0, d1=2, a0=s, a1=SEED[k], frame=(0xA0, 12))
    print('seeded CP1=2 CP2=6 CP3=7')

    def snap(tag):
        v = d.setting(111)
        f, p = a.flagpid()
        z = [lo16(x) for x in a.read(list(range(909, 921))).values()]
        print('%-14s 111=%-4s flag=%-3s pid=%-3s zones=%s' % (tag, v, f, p, z))
        return v, f, p, z

    n = a.goto_tile(54)
    time.sleep(1); snap('CP1 +1s'); time.sleep(2); snap('CP1 +3s'); time.sleep(5); snap('CP1 +8s')
    st = d.c.status()
    print('status in preset:', json.dumps({k: v for k, v in st.items() if k in ('phase', 'panels', 'gui')}, default=str)[:400])
    for _ in range(2):     # any late fights should show by now
        time.sleep(3); snap('CP1 +~14s')

    for target in (55, 56, 57):
        c.dial('sub', 1)
        time.sleep(1.2)
        c.settle(max_s=6, still=3)
        snap('-> %d +0s' % target)
        time.sleep(2); snap('-> %d +3s' % target)
        time.sleep(5); snap('-> %d +8s' % target)
    st = d.c.status()
    print('status after 57:', json.dumps({k: v for k, v in st.items() if k in ('phase', 'panels', 'gui')}, default=str)[:400])
    print('state: %s' % (a.state(),))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
