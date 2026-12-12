"""Wait until the given instances answer /api/status with the wanted phase (default: running).
    python waitup.py <port>:<token>[:phase] ...   (timeout 150 s)"""
import sys
import time

sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import om

want = []
for a in sys.argv[1:]:
    p = a.split(':')
    want.append((int(p[0]), p[1], p[2] if len(p) > 2 else 'running'))
t0 = time.time()
done = set()
while len(done) < len(want) and time.time() - t0 < 150:
    for i, (port, token, phase) in enumerate(want):
        if i in done:
            continue
        try:
            s = om.Client(port, token).status()
            if s.get('phase') == phase:
                done.add(i)
                print('%d: %s after %.0f s' % (port, phase, time.time() - t0))
        except Exception as e:
            pass
    time.sleep(2)
print('not ready:', [w[0] for i, w in enumerate(want) if i not in done])
