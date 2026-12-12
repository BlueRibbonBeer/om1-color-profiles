"""Smoke-test a capture on the running instance: S1 (half press), S2 (full press), then report.
    python shoot.py <port> <token>"""
import json, sys, time, urllib.request
sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import om
port, token = int(sys.argv[1]), sys.argv[2]
c = om.Client(port, token)
op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
def card():
    try:
        q = urllib.request.Request('http://127.0.0.1:%d/api/card?timeout=30' % port, headers={'x-token': token})
        d = json.loads(op.open(q, timeout=40).read())
        v = d.get('volume') or {}
        return v.get('files') if isinstance(v, dict) else None
    except Exception as e:
        return 'EXC ' + str(e)[:80]
def count(files):
    if files is None:
        return '?'
    n = 0
    for f in files:
        n += 1 + count(f.get('files')) if isinstance(f, dict) else 0
    return n
def get(sid):
    q = urllib.request.Request('http://127.0.0.1:%d/api/debug?timeout=120' % port, data=json.dumps({'op': 'setting', 'setting': sid}).encode(),
                               headers={'x-token': token, 'Content-Type': 'application/json'}, method='POST')
    return json.loads(op.open(q, timeout=130).read())['setting']['value']
before = count(card())
c.inp({'type': 'key', 'id': 's1', 'action': 'down'}); time.sleep(1.2)
c.inp({'type': 'key', 'id': 's1', 'action': 'up'}); time.sleep(1.0)
c.inp({'type': 'key', 'id': 's2', 'action': 'down'}); time.sleep(2.5)
c.inp({'type': 'key', 'id': 's2', 'action': 'up'}); time.sleep(4)
c.settle(max_s=10)
s = c.status()
rec = (s.get('last') or {}).get('record') or {}
after = count(card())
print('111 before=%d after=%s | phase=%s | state=%s | error=%s | card files %s -> %s' % (
    0, get(111), s.get('phase'), (rec.get('state_after') or '?')[6:], json.dumps(s.get('error'))[:200], before, after))
