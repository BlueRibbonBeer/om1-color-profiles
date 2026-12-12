"""Read settings by id through the debug API.   python settings.py <port> <token> <id,id,...>"""
import sys, json, urllib.request
port, token, ids = int(sys.argv[1]), sys.argv[2], [int(x) for x in sys.argv[3].split(',')]
op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
out = []
for s in ids:
    q = urllib.request.Request('http://127.0.0.1:%d/api/debug?timeout=120' % port,
        data=json.dumps({'op': 'setting', 'setting': s}).encode(),
        headers={'x-token': token, 'Content-Type': 'application/json'}, method='POST')
    try:
        r = json.loads(op.open(q, timeout=130).read())
        out.append('%d=%s' % (s, r['setting']['value'] if r.get('ok') else 'ERR:' + str(r.get('error'))[:40]))
    except Exception as e:
        out.append('%d=EXC:%s' % (s, str(e)[:40]))
print('  '.join(out))
