"""Open the stock Color Creator editor on the BASE firmware and see how it writes settings.

    python -u -I explore_cc.py <port> <token> [phase]

phase 'find'   : from the Picture Mode panel with mode 21, try inputs until the CC ctor runs
phase 'edit'   : (editor left open by 'find' in the same process) turn dials / move the cursor
                 and log every settings write (sid, value, caller)
"""
import struct
import sys
import time

sys.path.insert(0, '../stage0-tools')
sys.path.insert(0, '../stage1-tools')
import omdbg
import verify_a as V

SVC = 0x60b7b75f
CTOR = 0x611aecc4        # the stock CC editor's ctor (forces 111 := 21)


def num(x):
    return int(x, 16) if isinstance(x, str) else x


def lo16(v):
    return v & 0xFFFF


def main(argv):
    port, tok = int(argv[0]), argv[1]
    phase = argv[2] if len(argv) > 2 else 'find'
    a = V.Inst(port, tok)
    d = a.d
    if not a.wait():
        print('not up'); return 1

    def u32(addr):
        return struct.unpack('<I', d.read(addr, 4))[0]

    r = d.call(SVC, frame=(0, 4))
    svc = num(r['regs']['a0'])
    tab = u32(svc)
    wfn, rfn = u32(tab + 4), u32(tab + 12)
    print('service obj 0x%x: write fn 0x%x, read fn 0x%x' % (svc, wfn, rfn), flush=True)

    if not a.goto_pm():
        print('no PM page: %s' % (a.state(),)); return 1
    # walk to Color Creator (21): one detent at a time, shortest way by trial
    cur = d.setting(111)
    step, n = 1, 0
    while cur != 21 and n < 70:
        d0 = abs(cur - 21)
        a.c.dial('sub', step); time.sleep(0.6); a.c.settle(max_s=3, still=2); n += 1
        new = d.setting(111)
        if new == cur:
            break
        cur = new
    print('mode 111 = %s after %d detents' % (cur, n), flush=True)
    if cur != 21:
        print('did not reach 21'); return 1

    pcs = [CTOR, 0x61210878, 0x611aed27, wfn]
    pr = d.probe(pcs=pcs, stack=[[wfn, 3], [CTOR, 2]])
    print('probe:', pr.get('ok'), pr.get('hooked'), flush=True)

    def hits(tag):
        h = d.hits(400)
        out = []
        for x in h.get('hits', []):
            rg = x.get('regs', {})
            row = [x['pc'], 'd0=%s d1=%s a0=%s a1=%s' % (num(rg.get('d0')), num(rg.get('d1')), num(rg.get('a0')), num(rg.get('a1')))]
            if x.get('stack'):
                row.append('stack=' + ' '.join(x['stack']))
            out.append(' '.join(str(v) for v in row))
        print('  [%s] hits=%d: %s' % (tag, len(out), ' | '.join(out[:14])), flush=True)

    if phase == 'find':
        hits('armed')      # the ctor may already have run when 21 got selected
        seq = [('key', 'ok'), ('key', 'right'), ('dial', 'sub', 1), ('dial', 'main', 1), ('key', 'js_press'), ('key', 'down'), ('key', 'up'), ('key', 'left')]
        for s in seq:
            if s[0] == 'key':
                a.key(s[1])
            else:
                a.c.dial(s[2], s[3]); time.sleep(0.7); a.c.settle(max_s=3, still=2); time.sleep(0.5)
            st = d.state()
            print('%-14s -> gui %s | 111=%s' % (s, st.get('gui'), d.setting(111)), flush=True)
            hits(str(s))
    else:
        for s in [('dial', 'sub', 1), ('dial', 'sub', 1), ('dial', 'main', 1), ('dial', 'main', 1), ('key', 'js_right'), ('dial', 'sub', 1), ('key', 'js_left'), ('key', 'js_up'), ('dial', 'sub', 1)]:
            if s[0] == 'key':
                a.key(s[1])
            else:
                a.c.dial(s[2], s[3]); time.sleep(0.7); a.c.settle(max_s=3, still=2); time.sleep(0.5)
            vals = d.settings(list(range(909, 921)) + [902, 111])
            print('%-16s 909-920=%s 902=%s 111=%s' % (s, [lo16(vals[i]) for i in range(909, 921)], vals[902], vals[111]), flush=True)
            hits(str(s))
            vals = d.settings(list(range(921, 933)))
            print('%-16s 921-932=%s' % ('', [lo16(vals[i]) for i in range(921, 933)]), flush=True)
    print('state: %s' % (a.state(),), flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
