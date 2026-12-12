"""stage 3: map the Picture Mode tile ring of the wheel build and find where it sticks.

    python -I walk_wheel.py <port> <token> [steps]

Walks the sub dial one detent at a time and prints, for each detent:
UI 111, raw 111 (0x6040b60c), 902, 967, and the panel state.  A detent where nothing
changes is a stuck point.
"""
import os
import sys
import time

OMS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(OMS, 'stage0-tools'))
sys.path.insert(0, os.path.join(OMS, 'stage1-tools'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import omdbg
import verify_a as V

RAWGET = 0x6040b60c


def main(argv):
    port, tok = int(argv[0]), argv[1]
    steps = int(argv[2]) if len(argv) > 2 else 70
    a = V.Inst(port, tok)
    if not a.wait():
        print('instance did not come up: %s' % (a.state(),)); return 1
    if not a.goto_pm():
        print('did not reach the Picture Mode page: %s' % (a.state(),)); return 1

    def raw111():
        r = a.d.call(RAWGET, d0=111, frame=(0, 4))
        return int(r['regs']['d0'], 16) if r.get('ok') else -1

    prev = None
    stuck = []
    for i in range(steps):
        vals = a.read((111, 902, 967))
        if not isinstance(vals.get(111), int):
            print('%3d: read error %s' % (i, vals))
            prev = None
            a.c.dial('sub', 1)
            time.sleep(0.7)
            a.c.settle(max_s=3, still=2)
            continue
        raw = raw111()
        phase, st = a.state()
        tag = '' if (prev is None or (vals[111], raw) != prev) else '  <<< NO CHANGE'
        print('%3d: UI %-3d raw %-4d 902=%d 967=%d  %s%s' % (
            i, vals[111], raw, vals[902] & 0xFFFF, vals[967] & 0xFFFF,
            ((st or '?').split(',')[0])[:40], tag))
        if prev is not None and (vals[111], raw) == prev:
            stuck.append(i)
        prev = (vals[111], raw)
        a.c.dial('sub', 1)
        time.sleep(0.7)
        a.c.settle(max_s=3, still=2)
        time.sleep(0.3)
    print('stuck detents: %s' % (stuck,))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
