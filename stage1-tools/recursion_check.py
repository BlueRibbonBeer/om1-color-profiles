"""stage 1: how often the refresh, its caller and the hook are entered for one adjacent dial step (recursion check).

    python -I recursion_check.py <port> <token>
A fresh instance is assumed (the menu's Picture Mode row).  Each line: one dial detent to the next tile.
"""
import os, sys, threading, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import verify_a as V

REFRESH, CALLER, HOOK = 0x603f60a8, 0x603f6818, 0x6030f05c
a = V.Inst(int(sys.argv[1]), sys.argv[2])
if not a.wait():
    print('not up'); sys.exit(1)
time.sleep(2)
if not a.goto_pm():
    print('not on the Picture Mode page: %s' % (a.state(),)); sys.exit(1)
a.select(54)
bad = []


def measure(title, v):
    counts = {REFRESH: 0, CALLER: 0, HOOK: 0}
    a.d.dbg({'op': 'break', 'pcs': [hex(p) for p in counts]})
    fin = [False]

    def drive():
        a.select(v); fin[0] = True
    threading.Thread(target=drive, daemon=True).start()
    t0 = time.time()
    while time.time() - t0 < 90 and not fin[0]:
        r = a.d.dbg({'op': 'cont', 'maxMs': 3000})
        if r and r.get('stop') == 'break':
            counts[int(r['regs']['pc'], 16)] += 1
            if sum(counts.values()) > 300:
                break
        else:
            st = a.d.dbg({'op': 'state'})
            if st.get('state') == 'halted':
                a.d.dbg({'op': 'resume'})
    a.d.detach(); time.sleep(0.5)
    ok = counts[REFRESH] == 1 and counts[CALLER] >= 1 and a.d.setting(111) == v
    print('%-40s refresh %d, caller %d, hook %d; 111 = %d  %s' % (title, counts[REFRESH], counts[CALLER], counts[HOOK], a.d.setting(111), 'ok' if ok else 'UNEXPECTED'))
    if not ok:
        bad.append(title)


measure('53 -> 54 Color Profile 1 (enter)', 54)
measure('54 -> 55 Color Profile 2', 55)
measure('55 -> 56 Color Profile 3', 56)
measure('56 -> 57 Monochrome Profile 1', 57)
measure('57 -> 58 Monochrome Profile 2', 58)
measure('58 -> 59 Monochrome Profile 3', 59)
measure('59 -> 63 ART 16 (leave)', 63)
measure('63 -> 59 Monochrome Profile 3 (back)', 59)
a.select(62)
measure('62 -> 61 (stock -> stock, after profiles)', 61)
measure('61 -> 62 (stock -> stock)', 62)
measure('62 -> 54 Color Profile 1 (enter)', 54)
measure('54 -> 62 (leave backwards)', 62)
print('RESULT: %s' % ('PASS' if not bad else 'FAIL %s' % bad))
