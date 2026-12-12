"""stage 3: arm a stopping breakpoint and dial from tile 59 into 58's slot through the real GUI.

    python -I bp_gui.py <port> <token>
"""
import os
import re
import sys
import threading
import time

OMS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(OMS, 'stage0-tools'))
sys.path.insert(0, os.path.join(OMS, 'cp2-tools'))
sys.path.insert(0, os.path.join(OMS, 'stage1-tools'))
import fwidx
import omdbg
import verify_a as V

VT_SEARCH = 0x603f782f
NOTE = VT_SEARCH - 0x10021020


def main(argv):
    port, tok = int(argv[0]), argv[1]
    im = fwidx.Img('e146')
    a = V.Inst(port, tok)
    d = a.d
    if not a.goto_pm():
        print('not on page: %s' % (a.state(),)); return 1
    cur = d.setting(111)
    for _ in range(12):
        if cur == 59:
            break
        a.c.dial('sub', -1)
        time.sleep(0.8)
        a.c.settle(max_s=4, still=2)
        cur = d.setting(111)
    print('positioned: UI %s (want 59)' % cur)
    if cur != 59:
        print('could not reach 59'); return 1
    d.detach()
    d.probe(pcs=[], mem=[])
    print('break:', d.dbg({'op': 'break', 'pcs': [hex(VT_SEARCH)]}))

    def drive():
        cc = omdbg.om.Client(port, tok)
        time.sleep(0.5)
        cc.dial('sub', 1)          # forward from 59 = into 58's slot
        time.sleep(2.5)
        cc.settle(max_s=6)

    threading.Thread(target=drive, daemon=True).start()
    t0 = time.time()
    captured = 0
    while time.time() - t0 < 50 and captured < 3:
        r = d.dbg({'op': 'cont', 'maxMs': 2500})
        stop = (r or {}).get('stop')
        if stop == 'break':
            g = r.get('regs') or {}
            d0 = int(g.get('d0', '0') or '0', 16)
            if d0 not in (57, 58, 59):
                d.dbg({'op': 'resume'})
                continue
            st = d.dbg({'op': 'stack', 'words': 200})
            chain = []
            for line in (st.get('stack') or []):
                m = re.match(r'\w+\+0x([0-9a-f]+) 0x[0-9a-f]+: 0x([0-9a-f]+)', str(line))
                if not m:
                    continue
                v = int(m.group(2), 16)
                if not (fwidx.BASE <= v < fwidx.BASE + len(im.img)) or im.index(v) < 0:
                    continue
                e = im.entry(v)
                if e is not None and (not chain or chain[-1][0] != e):
                    chain.append((e, v))
            print('BREAK vt_search d0=%d d1=%s a0=%s' % (d0, g.get('d1'), g.get('a0')))
            for e, v in chain[:14]:
                info = im.entry_info(e)
                print('   fn 0x%08x  ret 0x%08x  size %s' % (e, v, info[1] if info else '?'))
            captured += 1
            d.dbg({'op': 'resume'})
        else:
            st = d.dbg({'op': 'state'})
            if st.get('state') == 'halted':
                d.dbg({'op': 'resume'})
            if not any(t.is_alive() for t in threading.enumerate() if t is not threading.current_thread()):
                break
    print('cleared:', d.dbg({'op': 'break', 'pcs': []}))
    d.dbg({'op': 'detach'})
    print('111 now =', d.setting(111))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
