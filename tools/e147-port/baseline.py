#!/usr/bin/env python3
"""The same short input sequence against an instance, printing the state change and the firmware's
errlog after every input -- to compare the port with stock OM-3 (or anything else) step by step.

    python -I baseline.py PORT TOKEN OUTDIR
"""
import json
import sys
import time
import urllib.request
from pathlib import Path

port, token, outdir = int(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
outdir.mkdir(parents=True, exist_ok=True)
op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
U = f'http://127.0.0.1:{port}'


def get(path, raw=False):
    q = urllib.request.Request(U + path, headers={'x-token': token})
    with op.open(q, timeout=60) as r:
        b = r.read()
    return b if raw else json.loads(b)


def post(path, body):
    h = {'x-token': token, 'Content-Type': 'application/json'}
    q = urllib.request.Request(U + path + ('?timeout=100' if path == '/api/debug' else ''),
                               data=json.dumps(body).encode(), headers=h, method='POST')
    with op.open(q, timeout=120) as r:
        return json.loads(r.read())


def rec():
    s = get('/api/status?after=0')
    return s, (s.get('last') or {}).get('record') or {}


def report(label, tag=None):
    s, r = rec()
    n = len(get('/api/frame?after=0', raw=True)) if tag else '-'
    if tag:
        (outdir / tag).write_bytes(get('/api/frame?after=0', raw=True))
    print(f'{label:<14} {str(r.get("state_before"))[:44]:<46} -> {str(r.get("state_after"))[:44]:<46} '
          f'errlog={json.dumps(r.get("errlog"))} png={n} phase={s.get("phase")} err={s.get("error")}')


def key(k, wait=1.8):
    post('/api/input', {'type': 'key', 'id': k, 'action': 'down'})
    time.sleep(0.15)
    post('/api/input', {'type': 'key', 'id': k, 'action': 'up'})
    time.sleep(wait)


def dial(n=1, wait=1.6):
    post('/api/input', {'type': 'dial', 'id': 'sub', 'detents': n})
    time.sleep(wait)


def setting(sid):
    r = post('/api/debug', {'op': 'setting', 'setting': sid})
    return (r.get('setting') or {}).get('value')


s = get('/api/status?after=0')
print('phase:', s.get('phase'), '| error:', s.get('error'))
report('start', 'b00-start.png')
key('ok'); report('OK', 'b01-ok.png')
for i in range(1, 5):
    dial(1); report(f'dial +1 #{i}', f'b02-dial{i}.png')
    print(f'{"":<14} setting 111 = {setting(111)}')
key('ok'); report('OK', 'b03-ok.png')
post('/api/input', {'type': 'key', 'id': 's1', 'action': 'down'}); time.sleep(2.5); report('S1 down', 'b04-s1.png')
post('/api/input', {'type': 'key', 'id': 's2', 'action': 'down'}); time.sleep(3.0); report('S2 down', 'b05-s2.png')
post('/api/input', {'type': 'key', 'id': 's2', 'action': 'up'}); time.sleep(2.0); report('S2 up')
post('/api/input', {'type': 'key', 'id': 's1', 'action': 'up'}); time.sleep(1.5); report('S1 up')
key('menu'); report('MENU', 'b06-menu.png')
key('down', 1.2); report('DOWN', 'b07-down.png')
key('ok'); report('OK', 'b08-ok.png')
key('menu', 1.2); report('MENU', 'b09-menu.png')
