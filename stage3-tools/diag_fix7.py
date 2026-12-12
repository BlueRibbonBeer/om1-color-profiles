"""fix7 diagnosis: where does the dial stop changing the mode?

    python -u diag_fix7.py <port> <token>

Unbuffered, small limits, prints (111, flag, pid) after every detent:
  A. plain stock walk (does the ring move at all on this build?);
  B. committed walk to tile 54, then four more detents (does it stop at the arming?).
"""
import sys
import time

sys.path.insert(0, '../stage0-tools')
sys.path.insert(0, '../stage1-tools')
sys.path.insert(0, '.')
import verify_fix6 as F


def main(argv):
    port, tok = int(argv[0]), argv[1]
    a = F.Inst(port, tok)
    d, c = a.d, a.c
    if not a.wait():
        print('not up', flush=True); return 1
    print('up: %s' % (a.state(),), flush=True)
    if not a.goto_pm():
        print('no PM page: %s' % (a.state(),)); return 1
    print('on the PM page', flush=True)

    def show(tag):
        v = d.setting(111)
        fp = a.flagpid()
        print('%-12s 111=%-4s flag=%-3s pid=%-3s' % (tag, v, fp[0], fp[1]), flush=True)
        return v

    print('--- A. plain stock detents (backward +1) ---', flush=True)
    show('start')
    for i in range(6):
        c.dial('sub', 1)
        time.sleep(0.6)
        c.settle(max_s=4, still=2)
        show('A+%d' % (i + 1))

    print('--- B. to tile 54 (committed walk, limit 12) ---', flush=True)
    n = a.goto_tile(54, limit=12)
    print('goto_tile(54) -> %s' % n, flush=True)
    show('after-54')
    for i in range(4):
        c.dial('sub', -1)
        time.sleep(0.6)
        c.settle(max_s=4, still=2)
        show('B+%d(-1)' % (i + 1))
    print('state: %s' % (a.state(),), flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
