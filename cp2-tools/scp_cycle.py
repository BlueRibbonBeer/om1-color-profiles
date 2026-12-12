"""Open the super control panel, turn the sub dial on its Picture Mode cell and print setting 111 after each detent.
    python scp_cycle.py <port> <token> <n1>,<n2>,...     (detents: -1 = next / toward ART 16, +1 = previous)"""
import json
import sys
import time
import urllib.request

sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import om

port, token = int(sys.argv[1]), sys.argv[2]
detents = [int(x) for x in sys.argv[3].split(',')]
c = om.Client(port, token)
op = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def get(sid):
    q = urllib.request.Request('http://127.0.0.1:%d/api/debug?timeout=120' % port, data=json.dumps({'op': 'setting', 'setting': sid}).encode(),
                               headers={'x-token': token, 'Content-Type': 'application/json'}, method='POST')
    return json.loads(op.open(q, timeout=130).read())['setting']['value']


def state():
    return (((c.status().get('last') or {}).get('record') or {}).get('state_after') or '?')


st = state()
for _ in range(6):
    if 'DIRECT_PICTUREMODE' in st or 'MENU_DTL_SCP' in st or 'SS_MENU/' in st or 'SS_REC/' in st:
        c.key('menu'); time.sleep(3); c.settle(); st = state()
    else:
        break
c.key('ok'); time.sleep(1.5); c.settle(max_s=3.0)
st = state()
print('after OK: %s   111=%d' % (st, get(111)))
if 'MENU_DTL_SCP' not in st:
    print('NOT ON THE SUPER CONTROL PANEL - stop'); sys.exit(2)
out = []
for d in detents:
    c.dial('sub', d)
    time.sleep(1.5)
    out.append(get(111))
s = c.status()
st = state()
print('111 after each detent: %s' % out)
print('state=%s phase=%s error=%s' % (st[6:], s.get('phase'), json.dumps(s.get('error'))[:160]))
