"""stage 3: which pcs read the 111 value table's 54/57/58/59 words during a write, and where does 57 divert.

    python -I probe_lookup.py <port> <token>
"""
import os
import re
import sys
import threading
import time

OMS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(OMS, 'stage0-tools'))
sys.path.insert(0, os.path.join(OMS, 'stage1-tools'))
import omdbg

WRITER = 0x603e94bd
VT = 0x6002a700
WORDS = {VT + 4 * 40: 54, VT + 4 * 43: 57, VT + 4 * 44: 58, VT + 4 * 45: 59}


def main(argv):
    d = omdbg.Dbg(int(argv[0]), argv[1], 'e146')
    c = omdbg.om.Client(int(argv[0]), argv[1])
    d.detach()
    d.probe(pcs=[], mem=[])
    d.dbg({"op": "watch", "list": [{"addr": hex(a), "len": 4, "action": "stop"} for a in WORDS]})

    results = {}

    def run_write(v):
        stops = []

        def drive():
            dd = omdbg.Dbg(int(argv[0]), argv[1], 'e146')
            time.sleep(0.3)
            dd.call(WRITER, d0=0, d1=2, a0=111, a1=v, frame=(0xA0, 12))
            time.sleep(0.4)
            dd.detach()

        threading.Thread(target=drive, daemon=True).start()
        t0 = time.time()
        while time.time() - t0 < 25:
            r = d.dbg({'op': 'cont', 'maxMs': 3000})
            stop = (r or {}).get('stop')
            st = d.dbg({'op': 'state'})
            if st.get('state') == 'halted' and stop not in ('watch', 'break'):
                d.dbg({'op': 'resume'})
            if stop in ('watch', 'break'):
                g = r.get('regs') or {}
                w = (r.get('watch') or [{}])[0] if isinstance(r.get('watch'), list) else (r.get('watch') or {})
                pc = int(g.get('pc', '0') or '0', 16)
                stops.append((pc, str(w)[:80], g.get('d0'), g.get('d1'), g.get('a0')))
            if not threading.enumerate()[1:] if False else False:
                break
            # finish when the drive thread is done and no new stops for a round
            if stop is None and not any(t.is_alive() for t in threading.enumerate() if t is not threading.current_thread()):
                break
        results[v] = stops
        d.dbg({'op': 'resume'})

    for v in (56, 57):
        run_write(v)
        print('=== write 111 := %d: %d stops' % (v, len(results[v])))
        seen = set()
        for pc, w, d0, d1, a0 in results[v][:40]:
            k = (pc, w)
            if k in seen:
                continue
            seen.add(k)
            print('  pc 0x%08x  watch %s  d0=%s d1=%s a0=%s' % (pc, w, d0, d1, a0))
    d.dbg({'op': 'watch', 'list': []})
    print('111 =', omdbg.Dbg(int(argv[0]), argv[1], 'e146').setting(111))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
