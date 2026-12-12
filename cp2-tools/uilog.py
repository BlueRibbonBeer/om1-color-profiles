"""Print the state transitions of the last N inputs.   python uilog.py <port> <token> [N]"""
import sys, json, urllib.request
port, token, n = int(sys.argv[1]), sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 12
op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
q = urllib.request.Request('http://127.0.0.1:%d/api/log' % port, headers={'x-token': token})
d = json.loads(op.open(q, timeout=30).read())
for r in d['inputs'][-n:]:
    rec = r.get('record') or {}
    i = r.get('input') or {}
    print('%-26s %s -> %s' % (rec.get('token') or json.dumps(i)[:26], (rec.get('state_before') or '')[6:], (rec.get('state_after') or '')[6:]))
