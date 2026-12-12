"""stage 3: does the settings library itself accept 111 := 54..59 on the wheel build?

    python -I probe_set111.py <port> <token>
"""
import os
import sys
import time

OMS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(OMS, 'stage0-tools'))
sys.path.insert(0, os.path.join(OMS, 'stage1-tools'))
import omdbg

RAWGET = 0x6040b60c
WRITER = 0x603e94bd


def main(argv):
    d = omdbg.Dbg(int(argv[0]), argv[1], 'e146')
    for v in (53, 54, 55, 56, 57, 58, 59, 63):
        r = d.call(WRITER, d0=0, d1=2, a0=111, a1=v, frame=(0xA0, 12))
        ok = r.get('ok')
        ui = d.setting(111)
        rr = d.call(RAWGET, d0=111, frame=(0, 4))
        raw = int(rr['regs']['d0'], 16) if rr.get('ok') else -1
        vals = d.settings((902, 967))
        print('write 111 := %2d: call %s  UI readback %s  raw %s  902=%d 967=%d' % (
            v, 'ok' if ok else 'ERR ' + str(r.get('error'))[:60], ui, raw,
            vals[902] & 0xFFFF, vals[967] & 0xFFFF))
        time.sleep(0.6)
    # back to a stock mode to leave things sane
    d.call(WRITER, d0=0, d1=2, a0=111, a1=1, frame=(0xA0, 12))
    print('restored 111 =', d.setting(111))
    d.detach()
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
