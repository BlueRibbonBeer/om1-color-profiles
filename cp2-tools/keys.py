"""Send inputs one at a time and print the GUI state the firmware reports after each; settings at the end.

    python keys.py <port> <token> "<input;input;...>" [id,id,...]
    inputs: key:<id> | sub:<n> | main:<n> | wait:<s>      (dial detents: -1 = toward ART 16, +1 = toward Vivid)
    python keys.py <port> <token> goto:<pm|menu|shooting|scp> "<input;...>" [ids]
"""
import json
import sys
import time
import urllib.request

sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import om

port, token = int(sys.argv[1]), sys.argv[2]
seq = sys.argv[3]
if seq.startswith('goto:'):                            # goto:<goal> "<input;...>" [ids]
    inputs = sys.argv[4] if len(sys.argv) > 4 else ''
    idarg = sys.argv[5] if len(sys.argv) > 5 else ''
else:                                                  # "<input;...>" [ids]
    inputs = seq
    idarg = sys.argv[4] if len(sys.argv) > 4 else ''
ids = [int(x) for x in idarg.split(',')] if idarg else []
c = om.Client(port, token)
op = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def get(sid):
    q = urllib.request.Request('http://127.0.0.1:%d/api/debug?timeout=120' % port,
                               data=json.dumps({'op': 'setting', 'setting': sid}).encode(),
                               headers={'x-token': token, 'Content-Type': 'application/json'}, method='POST')
    r = json.loads(op.open(q, timeout=130).read())
    return r['setting']['value'] if r.get('ok') else 'ERR'


def state():
    s = c.status()
    if s.get('phase') != 'running':
        return 'PHASE=%s %s' % (s.get('phase'), json.dumps(s.get('error'))[:160])
    return (((s.get('last') or {}).get('record') or {}).get('state_after') or '?')[6:]


def one(act):
    if act.startswith('key:'):
        c.key(act[4:])
    elif act.startswith('sub:'):
        c.dial('sub', int(act[4:]))
    elif act.startswith('main:'):
        c.dial('main', int(act[5:]))
    c.settle()
    time.sleep(0.8)


print('start  %s' % state())
if seq.startswith('goto:'):
    goal = seq[5:]
    st = state()
    fresh = st == '?'                              # no input yet: an instance started with --start menu sits on the menu
    for _ in range(6):                                   # leave whatever is open
        if not fresh and ('DIRECT_PICTUREMODE' in st or 'MENU_DTL_SCP' in st or 'SS_MENU/' in st or 'SS_REC/' in st):
            c.key('menu'); time.sleep(3); c.settle(); st = state()
        else:
            break
    if goal in ('menu', 'pm'):
        if not fresh:
            c.key('menu'); time.sleep(3); c.settle()
        print('menu   %s' % state())
        if goal == 'pm':
            c.key('ok'); time.sleep(2); c.settle()
    elif goal == 'scp':                              # the menu is open (or just closed): close it, then OK on the shooting screen
        if not fresh:
            c.key('menu'); time.sleep(3); c.settle()
        c.key('menu'); time.sleep(3); c.settle()     # leave the menu for the shooting screen
        c.key('ok'); time.sleep(1.5); c.settle(max_s=3.0)
    elif goal == 'shooting':
        if fresh:
            c.key('menu'); time.sleep(3); c.settle()
    print('goto   %s' % state())
    for act in inputs.split(';'):
        if act.startswith('wait:'):
            time.sleep(float(act[5:]))
            continue
        if act:
            one(act)
        print('%-9s %s' % (act, state()))
else:
    for act in inputs.split(';'):
        if act.startswith('wait:'):
            time.sleep(float(act[5:]))
            continue
        if act:
            one(act)
        print('%-9s %s' % (act, state()))
if ids:
    print('settings: ' + '  '.join('%d=%s' % (i, get(i)) for i in ids))
