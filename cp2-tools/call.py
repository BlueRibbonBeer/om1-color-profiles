"""Call a firmware function through the debug API and print d0-d3/a0-a3.   python call.py <port> <token> <fn> [d0,d1,d2,d3,a0,a1,a2,a3] [frame]"""
import sys, json, urllib.request
port, token, fn = int(sys.argv[1]), sys.argv[2], sys.argv[3]
regs = {}
if len(sys.argv) > 4 and sys.argv[4]:
    for k, v in zip(('d0', 'd1', 'd2', 'd3', 'a0', 'a1', 'a2', 'a3'), sys.argv[4].split(',')):
        if v != '':
            regs[k] = int(v, 0)
body = {'op': 'call', 'fn': fn, 'regs': regs}
if len(sys.argv) > 5:
    body['frame'] = json.loads(sys.argv[5])
q = urllib.request.Request('http://127.0.0.1:%d/api/debug?timeout=250' % port, data=json.dumps(body).encode(),
    headers={'x-token': token, 'Content-Type': 'application/json'}, method='POST')
op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
try:
    r = json.loads(op.open(q, timeout=260).read())
except Exception as e:
    print('EXC', str(e)[:200]); sys.exit(1)
if not r.get('ok'):
    print('ERR', json.dumps(r.get('error'))[:400]); sys.exit(1)
print('ok steps=%s regs=%s' % (r.get('steps'), ' '.join('%s=%s' % (k, r['regs'].get(k)) for k in ('d0', 'd1', 'd2', 'd3', 'a0', 'a1'))))
