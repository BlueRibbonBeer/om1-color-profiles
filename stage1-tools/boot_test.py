"""stage 1: the hook at boot.  step 1: select a profile on an instance that keeps its settings, power off (the firmware
saves); step 2 (after a restart with the same file): read the effective settings before any input.

    python -I boot_test.py <port> <token> step1 <mode value>
    python -I boot_test.py <port> <token> step2 <mode value>
"""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import verify_a as V
import build

port, tok, step, v = int(sys.argv[1]), sys.argv[2], sys.argv[3], int(sys.argv[4])
a = V.Inst(port, tok)
if not a.wait():
    print('not up: %s' % (a.state(),)); sys.exit(1)
if step == 'step1':
    print('on the Picture Mode page: %s (%s)' % (a.goto_pm(), a.state()))
    print('dial %s to reach mode %d' % (a.select(v), v))
    vals, bad, other = a.profile_errors(v)
    print('effective settings: %s  errors: %s %s' % ('OK' if not bad and not other else 'WRONG', bad, other))
    time.sleep(2)
    a.c.power(0)
    for _ in range(40):
        time.sleep(1.5)
        try:
            s = a.d.c.status()
        except Exception as e:
            print('instance gone (%s)' % type(e).__name__); break
        if s.get('phase') != 'running':
            print('after power off: phase %s error %s' % (s.get('phase'), s.get('error'))); break
else:
    vals = a.read(V.IDS)
    table = build.tables()[v - 54][1]
    got = {e: vals[e] for s, e in table}
    print('after boot, before any input: state %s' % (a.state(),))
    print('   111 = %d' % vals.get(111, a.d.setting(111)))
    print('   sectors 909..920: %s | 7 %d, 8 %d, 130 %d, 131 %d, 974 %d, 984 %d, 988 %d' % ([vals[i] for i in range(909, 921)], vals[7], vals[8], vals[130], vals[131], vals[974], vals[984], vals[988]))
    exp = {e: (0 if s == 0 else vals[s]) for s, e in table}      # the set's values as they are after boot
    ok = all(vals[i] == exp[i] for i in exp)
    print('   %s at boot (111 = %d): %s' % (build.tables()[v - 54][0], v, 'APPLIED by the hook at boot' if ok else 'NOT APPLIED %s' % {i: vals[i] for i in exp if vals[i] != exp[i]}))
    print('RESULT: %s' % ('PASS' if ok else 'FAIL'))
