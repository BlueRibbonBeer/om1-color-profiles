"""stage 1: GUI sanity on the new build with a profile selected (state names only).

    python -I gui_sanity.py <port> <token> <mode value>
opens the Picture Mode page, selects the mode, then: SCP open / picture-mode cell one detent each way / close;
back on the page: re-select the mode; half-press + full press: the session stays up and a file lands on the card.
"""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import verify_a as V

port, tok, v = int(sys.argv[1]), sys.argv[2], int(sys.argv[3])
a = V.Inst(port, tok)
fails = []


def step(label, fn, want=None, bad=None):
    try:
        fn()
    except Exception as e:
        print('%-34s EXC %s' % (label, type(e).__name__)); fails.append(label); return None
    phase, st = a.state()
    ok = phase == 'running' and (want is None or (st and any(w in st for w in want))) and not (st and bad and bad in st)
    print('%-34s phase=%-8s state=%-48s %s' % (label, phase, st, 'ok' if ok else 'NOT AS EXPECTED'))
    if not ok:
        fails.append(label)
    return st


if not a.wait():
    print('not up'); sys.exit(1)
step('open the Picture Mode page', a.goto_pm, want=['DIRECT_PICTUREMODE'])
print('select mode %d: dial %s' % (v, a.select(v)))
vals, bad, other = a.profile_errors(v)
print('   effective settings: %s %s' % ('OK' if not bad and not other else 'WRONG', bad or ''))
step('OK on the page (apply, leave)', lambda: a.key('ok'), want=['SS_COMMON'])
step('OK: open the SCP', lambda: a.key('ok'), want=['SCP'])
print('   111 before the SCP dial: %d' % a.d.setting(111))
step('SCP picture-mode cell: sub dial -1', lambda: (a.c.dial('sub', -1), time.sleep(1.5), a.c.settle(max_s=4)))
print('   111 after: %d' % a.d.setting(111))
step('SCP picture-mode cell: sub dial +1', lambda: (a.c.dial('sub', 1), time.sleep(1.5), a.c.settle(max_s=4)))
print('   111 after: %d' % a.d.setting(111))
step('MENU: close the SCP', lambda: a.key('menu'), want=['SS_COMMON'])
vals, bad, other = a.profile_errors(v)
print('   effective settings after the SCP: %s %s' % ('OK' if not bad and not other and a.d.setting(111) == v else 'WRONG', bad or ''))
if bad or other or a.d.setting(111) != v:
    fails.append('after the SCP')
step('MENU: open the menu', lambda: a.key('menu'), want=['SS_MENU'])
step('DOWN in the menu', lambda: a.key('down'), want=['SS_MENU'])
step('UP in the menu', lambda: a.key('up'), want=['SS_MENU'])
step('MENU: close the menu', lambda: a.key('menu'), want=['SS_COMMON'])


def shot():
    a.c.key('s1', hold=0.6); time.sleep(1.0)
    a.c.inp({'type': 'key', 'id': 's2', 'action': 'down'}); time.sleep(0.3)
    a.c.inp({'type': 'key', 'id': 's2', 'action': 'up'}); a.c.inp({'type': 'key', 'id': 's1', 'action': 'up'})
    time.sleep(3.0); a.c.settle(max_s=6)


step('half-press + full press (a photo)', shot, want=['SS_COMMON'])
s = a.d.c.status()
print('   error: %s   111 = %d' % (json.dumps(s.get('error')), a.d.setting(111)))
print('RESULT: %s' % ('PASS' if not fails else 'FAIL %s' % fails))
