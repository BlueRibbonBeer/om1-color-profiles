"""stage 1 build B: the bookkeeping (902/967 := the set number, 900/966 := the picture mode) next to build A's copying.

    python -I verify_b.py <port> <token>
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import verify_a as V

BOOK = [902, 967, 900, 966]
a = V.Inst(int(sys.argv[1]), sys.argv[2])
if not a.wait():
    print('not up'); sys.exit(1)
print('bookkeeping before any change: %s' % a.read(BOOK))
if not a.goto_pm():
    print('not on the page: %s' % (a.state(),)); sys.exit(1)
fails = []
for k, v in enumerate((54, 55, 56, 57, 58, 59)):
    n = a.select(v)
    vals, bad, other = a.profile_errors(v)
    b = a.read(BOOK)
    n_set = k % 3 + 1
    want = {902: n_set if k < 3 else 0, 967: n_set if k >= 3 else 0, 900: v if k < 3 else b[900], 966: v if k >= 3 else b[966]}
    ok = not bad and not other and n >= 0 and all(b[i] == want[i] for i in want)
    print('mode %d (%s): effective %s | 902=%d 967=%d 900=%d 966=%d  %s' % (v, V.TABS[k][0], 'OK' if not bad and not other else 'WRONG %s' % bad, b[902], b[967], b[900], b[966], 'ok' if ok else 'UNEXPECTED (wanted %s)' % want))
    if not ok:
        fails.append(v)
print('--- stock modes keep their behaviour ---')
for v in (1, 21, 63):
    n = a.select(v)
    vals, d = a.restore_errors()
    sb = a.read(BOOK)
    print('mode %d: never-written effective settings %s | 902=%d 967=%d 900=%d 966=%d' % (v, 'restored' if not d else 'NOT %s' % d, sb[902], sb[967], sb[900], sb[966]))
    if d:
        fails.append('stock %d' % v)
print('RESULT: %s' % ('PASS' if not fails else 'FAIL %s' % fails))
