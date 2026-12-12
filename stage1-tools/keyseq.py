"""stage 1: the same key sequence on two fresh instances (states after each input); the two state sequences must match.

    python -I keyseq.py <port new> <token new> <port cp2> <token cp2>
"""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import verify_a as V

SEQ = [('key', 'ok'), ('sub', -1), ('sub', -1), ('sub', -1), ('key', 'ok'), ('key', 'ok'), ('sub', -1), ('sub', 1), ('key', 'menu'), ('key', 'menu'),
       ('key', 'down'), ('key', 'up'), ('key', 'menu'), ('key', 'down'), ('key', 'menu'), ('key', 'menu'), ('key', 'menu'), ('key', 'ok'), ('key', 'menu'),
       ('key', 'menu'), ('key', 's1'), ('sub', 1), ('sub', 1), ('key', 'menu'), ('key', 'ok'), ('sub', -1), ('key', 'ok'), ('key', 'menu'), ('key', 'menu')]
new = V.Inst(int(sys.argv[1]), sys.argv[2]); ref = V.Inst(int(sys.argv[3]), sys.argv[4])
for x in (new, ref):
    if not x.wait():
        print('an instance is not up'); sys.exit(1)
    time.sleep(3)
trace = []
for kind, arg in SEQ:
    row = []
    for x in (new, ref):
        if kind == 'key':
            x.c.key(arg, hold=0.6 if arg == 's1' else 0.12)
        else:
            x.c.dial('sub', arg)
        time.sleep(2.0); x.c.settle(max_s=5); time.sleep(0.4)
        s = x.d.c.status(); rec = (s.get('last') or {}).get('record') or {}
        row.append((s.get('phase'), rec.get('state_after'), tuple(rec.get('writes') or [])))
    trace.append(((kind, arg), row))
bad = 0
for (inp, row) in trace:
    same = row[0] == row[1]
    bad += not same
    print('%-10s new: %-8s %-50s writes=%-2s | cp2: %-8s %-50s %s' % (
        inp[0] + ':' + str(inp[1]), row[0][0], row[0][1], len(row[0][2]), row[1][0], row[1][1], 'SAME' if same else 'DIFFERENT'))
    if not same and row[0][2] != row[1][2]:
        print('      writes new=%s cp2=%s' % (row[0][2], row[1][2]))
print('RESULT: %d of %d inputs differ' % (bad, len(trace)))
print('settings at the end: new %s | cp2 %s' % (new.read([111, 7, 8, 130, 974]), ref.read([111, 7, 8, 130, 974])))
