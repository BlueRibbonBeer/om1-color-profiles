"""stage 1 build C: the three monochrome ideas.  Numbers only: the raw picture mode, the 361 mark, the effective settings.

    python -I verify_c.py <port> <token>
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import verify_a as V

RAWGET = 0x6040b60c
a = V.Inst(int(sys.argv[1]), sys.argv[2])
if not a.wait() or not a.goto_pm():
    print('not on the page: %s' % (a.state(),)); sys.exit(1)
fails = []


def raw111():
    r = a.d.call(RAWGET, d0=111, frame=(0, 4))
    return int(r['regs']['d0'], 16) if r.get('ok') else 'ERR'


for k, v in enumerate((54, 55, 56, 57, 58, 59)):
    n = a.select(v)
    vals, bad, other = a.profile_errors(v) if v in (54, 55, 56) else (None, None, None)
    b = a.read(V.IDS)
    raw = raw111()
    expect_raw = {54: 54, 55: 55, 56: 56, 57: 5, 58: 58, 59: 59}[v]
    mark = b.get(361)
    exp = {3: 'mono set 1 values', 4: 'mono set 2 values', 5: 'mono set 3 values'}.get(k)
    print('tile %d (dial %2d): raw 111 = %-4s (want %d)  361 = %-3s  sectors 909..920 = %s  130 = %d 131 = %d 974 = %d 984 = %d 988 = %d' % (
        v, n, raw, expect_raw, mark, [b[i] for i in range(909, 921)], b[130], b[131], b[974], b[984], b[988]))
    if raw != expect_raw or n < 0:
        fails.append((v, raw))
print('--- stock modes ---')
for v in (3, 1, 21):
    n = a.select(v)
    b = a.read(V.IDS)
    vals, d = a.restore_errors()
    print('mode %d (dial %2d): raw 111 = %-4s 130 = %d 131 = %d 974 = %d | never-written %s' % (v, n, raw111(), b[130], b[131], b[974], 'restored' if not d else 'NOT %s' % d))
    if d:
        fails.append(('stock', v))
print('RESULT: %s' % ('PASS' if not fails else 'FAIL %s' % fails))
