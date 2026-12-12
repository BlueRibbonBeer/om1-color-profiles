"""Does the creative-object pipeline run in the emulator on the BASE firmware when the picture mode changes?

    python -u -I trace_creative.py <port> <token>

Probes: the preset loader's family store (0x6053a8d9: a2 = creative object, d0 = family),
the call site of the loader (0x60539bbd), the prop station (0x603ddb70), the request packer (0x60540c39).
Walks a few picture modes and prints the hits; on a loader hit the creative object's fields are read.
"""
import struct
import sys
import time

sys.path.insert(0, '../stage0-tools')
sys.path.insert(0, '../stage1-tools')
import omdbg
import verify_a as V

P_FAMILY = 0x6053a8d9
P_CALL = 0x60539bbd
P_STATION = 0x603ddb70
P_PACK = 0x60540c39
STOCK_ORDER = [7, 0, 1, 2, 5, 3, 6, 28, 21, 29, 30, 9, 31, 32] + list(range(11, 54)) + [61, 62, 63]


def num(x):
    return int(x, 16) if isinstance(x, str) else x


def main(argv):
    port, tok = int(argv[0]), argv[1]
    a = V.Inst(port, tok)
    d = a.d
    if not a.wait():
        print('not up'); return 1
    if not a.goto_pm():
        print('no PM page: %s' % (a.state(),)); return 1
    pr = d.probe(pcs=[P_FAMILY, P_CALL, P_STATION, P_PACK])
    print('probe:', pr.get('ok'), pr.get('error', ''), flush=True)

    def u16(addr):
        b = d.read(addr, 2)
        return struct.unpack('<H', b)[0] if isinstance(b, bytes) else -1

    def u8(addr):
        b = d.read(addr, 1)
        return b[0] if isinstance(b, bytes) else -1

    def dump(tag):
        h = d.hits(200)
        for x in h.get('hits', []):
            rg = x.get('regs', {})
            print('  [%s] pc=%s d0=%s d1=%s d2=%s d3=%s a0=%s a1=%s a2=%s a3=%s' % (
                tag, x['pc'], num(rg.get('d0')), num(rg.get('d1')), num(rg.get('d2')), num(rg.get('d3')),
                num(rg.get('a0')), num(rg.get('a1')), num(rg.get('a2')), num(rg.get('a3'))), flush=True)
            if x['pc'] == '5053a8d9' or int(x['pc'], 16) == 0x5053a8d9:
                obj = num(rg.get('a2'))
                zones = [u16(obj + 37694 + 2 * i) for i in range(12)]
                print('      object 0x%x: family=%d 37690..3=%s set(37719)=%d 37720..2=%s zones=%s' % (
                    obj, num(rg.get('d0')), [u8(obj + 37690 + i) for i in range(4)], u8(obj + 37719),
                    [u8(obj + 37720 + i) for i in range(3)], zones), flush=True)

    dump('armed')
    cur = d.setting(111)
    print('mode 111 = %s' % cur, flush=True)
    targets = [21, 63, 9, 1]
    for t in targets:
        i, j = STOCK_ORDER.index(cur), STOCK_ORDER.index(t)
        n = 0
        while cur != t and n < 70:
            step = 1 if (i - j) % len(STOCK_ORDER) < (j - i) % len(STOCK_ORDER) else -1
            a.c.dial('sub', step); time.sleep(0.6); a.c.settle(max_s=3, still=2); n += 1
            new = d.setting(111)
            if new == cur:
                step = -step
                a.c.dial('sub', step); time.sleep(0.6); a.c.settle(max_s=3, still=2); n += 1
                new = d.setting(111)
            cur = new
        time.sleep(1.0)
        print('mode -> %s (%d detents)' % (cur, n), flush=True)
        dump('mode %s' % cur)
    print('state: %s' % (a.state(),), flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
