"""Q5 step 2: the STOCK firmware booting from the settings file the cp2 build left (setting 111 raw = 54).

    python -I q5_step2.py <port> <token>
Reads: boot phase, the getter's answer for 111 (and the group's raw value), the GUI's state; then walks the GUI:
Picture Mode page, the dial one step each way, SCP, a shot; each step's state and any error are printed.
"""
import sys, time, json
sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import omdbg

port, tok = int(sys.argv[1]), sys.argv[2]
d = omdbg.Dbg(port, tok, 'e146'); c = omdbg.om.Client(port, tok)
t0 = time.time()
while time.time() - t0 < 180:
    try:
        s = d.c.status()
        if s.get('phase') in ('running', 'off', 'aborted', 'error'): break
    except Exception: pass
    time.sleep(4)
s = d.c.status()
print('boot: %.0fs phase=%s error=%s' % (time.time() - t0, s.get('phase'), json.dumps(s.get('error'))[:300]))
try:
    print('settings after boot: %s' % d.settings([111, 896, 902, 967, 7, 8, 59, 105, 130, 131, 382, 383, 690, 909, 910]))
    # the group's raw value: the property read behind the getter (the getter itself answers the mapped value)
    r = d.call(0x6040b60c, d0=111, frame=(0x1c, 20))
    print('raw property read of 111: %s' % (json.dumps(r.get('regs', r))[:160] if r.get('ok') else json.dumps(r)[:200]))
except Exception as e:
    print('settings: %s' % type(e).__name__)


def step(label, act):
    try:
        act()
        time.sleep(2.2); c.settle(max_s=5); time.sleep(0.5)
        s = d.c.status(); rec = (s.get('last') or {}).get('record') or {}
        print('%-22s phase=%-8s state=%-50s writes=%s errlog=%s 111=%s' % (label, s.get('phase'), rec.get('state_after'), (rec.get('writes') or [])[:3], json.dumps(rec.get('errlog'))[:80], d.setting(111)))
    except Exception as e:
        print('%-22s EXC %s' % (label, type(e).__name__))

step('ok (open PM page)', lambda: c.key('ok'))
step('dial -1', lambda: c.dial('sub', -1))
step('dial +1', lambda: c.dial('sub', 1))
step('dial +1', lambda: c.dial('sub', 1))
step('dial -1', lambda: c.dial('sub', -1))
step('menu (leave page)', lambda: c.key('menu'))
step('menu (close menu)', lambda: c.key('menu'))
step('ok (SCP)', lambda: c.key('ok'))
step('menu (close SCP)', lambda: c.key('menu'))
def shot():
    c.key('s1', hold=0.6); time.sleep(1.0); c.inp({'type': 'key', 'id': 's2', 'action': 'down'}); time.sleep(0.3)
    c.inp({'type': 'key', 'id': 's2', 'action': 'up'}); c.inp({'type': 'key', 'id': 's1', 'action': 'up'})
step('half + full press', shot)
try:
    print('settings at end: %s' % d.settings([111, 7, 8, 105]))
    st = d.dbg({'op': 'stderr'})
    lines = st.get('stderr') or []
    print('stderr lines kept: %d' % len(lines))
    for ln in lines[-12:]:
        print('   ' + str(ln)[:200])
except Exception as e:
    print('end: %s' % type(e).__name__)
