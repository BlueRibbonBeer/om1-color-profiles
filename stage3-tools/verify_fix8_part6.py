"""fix8 closing check (after the WSL recycle ate the suite's tail): part 6 only.

    python -u verify_fix8_part6.py <port> <token>
"""
import sys
import time

sys.path.insert(0, '../stage0-tools')
sys.path.insert(0, '../stage1-tools')
sys.path.insert(0, '.')
import verify_fix6 as F

ZONES = list(range(909, 921))


def lo16(v):
    return v & 0xFFFF if isinstance(v, int) else v


def main(argv):
    port, tok = int(argv[0]), argv[1]
    a = F.Inst(port, tok)
    if not a.wait():
        print('not up'); return 1
    if not a.goto_pm():
        print('no PM page: %s' % (a.state(),)); return 1
    a.goto_mode(21); time.sleep(1.5)
    f, p = a.flagpid()
    print('stock CC direct: flag=%s pid=%s -> %s' % (f, p, 'OK' if f == 0 and p == 0 else 'FAIL'), flush=True)
    for v in (2, 0, 7, 21):
        a.goto_mode(v)
        time.sleep(0.8)
    vals = a.read(ZONES + [974, 984, 988])
    f, p = a.flagpid()
    cur = a.d.setting(111)
    ok = cur == 21 and f == 0 and all(lo16(vals[e]) == 0 for e in ZONES + [974, 988]) and lo16(vals[984]) == 2
    print('after a stock walk: 111=%s flag=%s vals=%s -> %s' % (
        cur, f, {e: lo16(vals[e]) for e in ZONES + [974, 984, 988]}, 'OK' if ok else 'FAIL'), flush=True)
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
