"""stage 3: break at 0x603f782f during 111 := <v>, dump the stack's return-address chain.

    python -I bp_vtsearch.py <port> <token> <value>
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

VT_SEARCH = 0x603f782f
WRITER = 0x603e94bd


def main(argv):
    port, tok, val = int(argv[0]), argv[1], int(argv[2])
    im = fwidx.Img('e146')
    d = omdbg.Dbg(port, tok, 'e146')
    d.detach()
    d.probe(pcs=[], mem=[])
    d.dbg({'op': 'break', 'pcs': [hex(VT_SEARCH - 0x10021020)]})

    def drive():
        dd = omdbg.Dbg(port, tok, 'e146')
        time.sleep(0.5)
        dd.call(WRITER, d0=0, d1=2, a0=111, a1=val, frame=(0xA0, 12))
        time.sleep(0.5)
        dd.detach()

    threading.Thread(target=drive, daemon=True).start()
    t0 = time.time()
    done = False
    while time.time() - t0 < 40 and not done:
        r = d.dbg({'op': 'cont', 'maxMs': 3000})
        stop = (r or {}).get('stop')
        if stop == 'break':
            g = r.get('regs') or {}
            st = d.dbg({'op': 'stack', 'words': 160})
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
            print('BREAK at vt_search: d0=%s d1=%s d2=%s a0=%s a1=%s' % (
                g.get('d0'), g.get('d1'), g.get('d2'), g.get('a0'), g.get('a1')))
            for e, v in chain[:14]:
                info = im.entry_info(e)
                print('   fn 0x%08x  ret 0x%08x  size %s' % (e, v, info[1] if info else '?'))
            done = True
        else:
            st = d.dbg({'op': 'state'})
            if st.get('state') == 'halted':
                d.dbg({'op': 'resume'})
            if not any(t.is_alive() for t in threading.enumerate() if t is not threading.current_thread()):
                break
    d.dbg({'op': 'break', 'pcs': []})
    d.dbg({'op': 'resume'})
    d.dbg({'op': 'detach'})
    print('111 now =', omdbg.Dbg(port, tok, 'e146').setting(111))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
