"""Trace the snap-back: who re-selects a CP tile after the mode left the preset.

    python -I trace_snapback.py <port> <token>

One process: probes stay attached while the dial moves.  Prints, per detent, the mode and the
probe hits (h1/h2/h3 inline hooks, the new_hook dispatch, the raw setter) in order.
"""
import sys
import time

sys.path.insert(0, '../stage0-tools')
sys.path.insert(0, '../stage1-tools')
sys.path.insert(0, '.')
import omdbg
import verify_a as V

PCS = [0x611aed43, 0x61212307, 0x612124ad, 0x6030f0d7, 0x603ea63f]


def num(x):
    try:
        return int(x, 16) if isinstance(x, str) else x
    except Exception:
        return x


def main(argv):
    port, tok = int(argv[0]), argv[1]
    d = omdbg.Dbg(port, tok, 'e146')
    c = omdbg.om.Client(port, tok)
    a = V.Inst(port, tok)
    if not a.goto_pm():
        print('no PM page: %s' % (a.state(),)); return 1

    def mode():
        v = d.setting(111)
        b = d.read(0x6030f464, 8)
        f, p = (int.from_bytes(b[0:4], 'little'), int.from_bytes(b[4:8], 'little')) if isinstance(b, bytes) else (-1, -1)
        return v, f, p

    print('start: 111=%s flag=%s pid=%s' % mode())
    r = d.probe(pcs=PCS)
    print('probe:', r.get('ok'), r.get('error', ''))

    def dump(tag):
        h = d.hits(1000)
        for hit in (h.get('hits') or []):
            regs = hit.get('regs') or {}
            print('   %-10s pc 0x%08x d0=%s d1=%s a0=%s a1=%s' % (
                tag, num(hit.get('pc')) or 0,
                num(regs.get('d0')), num(regs.get('d1')), num(regs.get('a0')), num(regs.get('a1'))))
        d.hits(0) if False else None

    # to CP1: reuse the walk from verify_fix6 (goto tile 54)
    import verify_fix6 as F
    ia = F.Inst(port, tok)
    n = ia.goto_tile(54)
    time.sleep(1.5)
    print('after CP1 (dial %d): 111=%s flag=%s pid=%s' % ((n,) + mode()))
    dump('cp1')

    # now one detent at a time toward 57 (forward: 55, 56, 57) and watch the fights
    for step in range(4):
        c.dial('sub', 1)
        time.sleep(0.7)
        c.settle(max_s=3, still=2)
        time.sleep(2.0)   # let any late GUI reconciliation fire
        print('detent +%d: 111=%s flag=%s pid=%s' % ((step + 1,) + mode()))
        dump('d%d' % (step + 1))
    print('state: %s' % (a.state(),))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
