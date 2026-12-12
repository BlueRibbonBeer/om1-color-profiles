"""stage 3: trace the value->index conversion during 111 writes with non-stopping probes.

    python -I probe_rowidx.py <port> <token>
"""
import os
import sys
import time

OMS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(OMS, 'stage0-tools'))
sys.path.insert(0, os.path.join(OMS, 'stage1-tools'))
import omdbg

WRITER = 0x603e94bd
PCS = [0x603f78ad, 0x603f782f, 0x603f7815, 0x603f76cd, 0x603f773d, 0x603f78e4, 0x603f7902, 0x603f7a8a]


def main(argv):
    d = omdbg.Dbg(int(argv[0]), argv[1], 'e146')
    for v in (56, 57, 58, 59, 55):
        d.probe(pcs=PCS, mem=[])
        d.call(WRITER, d0=0, d1=2, a0=111, a1=v, frame=(0xA0, 12))
        time.sleep(0.5)
        h = d.hits(4000)
        hits = h.get('hits') or h.get('records') or []
        print('=== 111 := %d : %d hits  (UI now %s)' % (v, len(hits), d.setting(111)))
        for rec in hits[-24:]:
            pc = rec.get('pc') or rec.get('pc0')
            regs = rec.get('regs') or {}
            keep = {k: regs.get(k) for k in ('d0', 'd1', 'd2', 'a0', 'a1') if regs.get(k) is not None}
            print('   pc %s  %s' % (pc, keep))
        d.probe(pcs=[], mem=[])
    d.detach()
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
