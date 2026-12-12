"""Fresh-instance sequence: presets 54 -> 55 -> 56 -> 57 -> 58 -> 59 -> stock 1, sampled.

    python -I trace_seq.py <port> <token>
"""
import sys
import time

sys.path.insert(0, '../stage0-tools')
sys.path.insert(0, '../stage1-tools')
sys.path.insert(0, '.')
import omdbg
import verify_fix6 as F   # FLAG auto-parsed from hook_a2.dis.txt

WRITER = 0x603e94bd
SETS = {1: list(range(921, 933)), 2: list(range(933, 945)), 3: list(range(945, 957))}


def lo16(v):
    return v & 0xFFFF if isinstance(v, int) else v


def main(argv):
    port, tok = int(argv[0]), argv[1]
    a = F.Inst(port, tok)
    d, c = a.d, a.c
    if not a.wait():
        print('not up'); return 1

    for k, ss in SETS.items():
        for s in ss:
            d.call(WRITER, d0=0, d1=2, a0=s, a1={1: 2, 2: 6, 3: 7}[k], frame=(0xA0, 12))
    print('seeded CP1=2 CP2=6 CP3=7; boot mode %s' % d.setting(111))
    if not a.goto_pm():
        print('no PM page: %s' % (a.state(),)); return 1

    def snap(tag):
        v = d.setting(111)
        f, p = a.flagpid()
        z = [lo16(x) for x in a.read(list(range(909, 921)) + [130, 131, 984]).values()]
        print('%-16s 111=%-4s flag=%-3s pid=%-3s 909-920=%s 130/131/984=%s/%s/%s' % (
            tag, v, f, p, z[0:12], z[12], z[13], z[14]))
        return v, f, p

    n = a.goto_tile(54)
    print('walk to 54: %d detents' % n)
    for t in (1, 3, 8):
        time.sleep(t if t == 1 else t - 1)
        snap('CP1 +%ds' % t)

    for target in (55, 56, 57, 58, 59):
        c.dial('sub', -1)
        time.sleep(1.2)
        c.settle(max_s=6, still=3)
        snap('-> %d +0s' % target)
        time.sleep(2); snap('-> %d +3s' % target)
        time.sleep(5); snap('-> %d +8s' % target)

    n = a.goto_tile(1)
    print('walk to stock 1: %d detents' % n)
    snap('Natural +0s')
    time.sleep(4); snap('Natural +4s')
    print('state: %s' % (a.state(),))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
