"""Q5 step 1: on the cp2 build with settings kept in a file, select Color Profile 1 through the UI, then power off.

    python -I q5_step1.py <port> <token>
"""
import sys, time, json
sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import omdbg

port, tok = int(sys.argv[1]), sys.argv[2]
d = omdbg.Dbg(port, tok, 'e146'); c = omdbg.om.Client(port, tok)
t0 = time.time()
while time.time() - t0 < 180:
    try:
        if d.c.status().get('phase') == 'running': break
    except Exception: pass
    time.sleep(4)
print('up after %.0fs: %s  settings %s' % (time.time() - t0, d.state()['gui'], d.settings([111])))
c.key('ok'); time.sleep(2.5); c.settle(max_s=5); time.sleep(0.5)
print('after ok: %s  111=%d' % (d.state()['gui'], d.setting(111)))
# turn toward ART 16 until the getter reads 54 (Color Profile 1): one detent per input, checked each time
steps, stuck = 0, 0
while steps < 80:
    v = d.setting(111)
    if v == 54: break
    c.dial('sub', -1); time.sleep(0.7); c.settle(max_s=3, still=2); steps += 1
    if d.setting(111) == v:
        stuck += 1
        if stuck > 4: break
    else:
        stuck = 0
print('dial steps %d -> 111=%d  (expect 54)  state %s' % (steps, d.setting(111), d.state()['gui']))
print('settings: %s' % d.settings([111, 896, 902, 967, 1710]))
time.sleep(3)
# the firmware's own power-off: it saves the settings; the session then closes
c.power(0)
for _ in range(40):
    time.sleep(1.5)
    try:
        s = d.c.status()
    except Exception as e:
        print('status: %s (instance gone)' % type(e).__name__); break
    if s.get('phase') not in ('running',): break
try:
    s = d.c.status(); print('after power off: phase %s error %s' % (s.get('phase'), json.dumps(s.get('error'))[:200]))
except Exception as e:
    print('after power off: no answer (%s)' % type(e).__name__)
