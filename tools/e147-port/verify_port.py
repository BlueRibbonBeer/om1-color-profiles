#!/usr/bin/env python3
"""Drive the E147-on-E143 port instance and check what the firmware says it is.

    python -I verify_port.py PORT TOKEN OUTDIR

Steps (each prints one line; the script stops at the first surprise):
  1. status must be 'running'
  2. the firmware's own name string (registry block 0x62f) and get_version() (0x618bba2f)
  3. screenshot of the start position, press OK (opens the Picture Mode tile page), screenshot
  4. step the tile cursor with the sub dial, screenshot after each step (the Color Profile and
     Monochrome Profile tiles are in the COLOR family of the creative dial)
  5. the GUI state names the firmware reports after each input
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


def get(path, raw=False, timeout=60):
    q = urllib.request.Request(U + path, headers={'x-token': token})
    with op.open(q, timeout=timeout) as r:
        b = r.read()
    return b if raw else json.loads(b)


def post(path, body, timeout=120):
    h = {'x-token': token, 'Content-Type': 'application/json'}
    q = urllib.request.Request(U + path + ('?timeout=100' if path == '/api/debug' else ''),
                               data=json.dumps(body).encode(), headers=h, method='POST')
    with op.open(q, timeout=timeout) as r:
        return json.loads(r.read())


def status():
    return get('/api/status?after=0')


def settle(max_s=10, still=3):
    t0, last, same = time.time(), None, 0
    while time.time() - t0 < max_s:
        s = status()
        if s.get('queue') == 0 and s.get('frame_seq') == last:
            same += 1
            if same >= still:
                return s
        else:
            same = 0
        last = s.get('frame_seq')
        time.sleep(0.25)
    return status()


def shot(name):
    b = get('/api/frame?after=0', raw=True)
    (outdir / f'{name}.png').write_bytes(b)
    return len(b)


def key(kid, hold=0.12):
    post('/api/input', {'type': 'key', 'id': kid, 'action': 'down'})
    time.sleep(hold)
    post('/api/input', {'type': 'key', 'id': kid, 'action': 'up'})


def dial(n, did='sub'):
    for _ in range(abs(n)):
        post('/api/input', {'type': 'dial', 'id': did, 'detents': 1 if n > 0 else -1})
        settle()
        time.sleep(0.3)


def state(s):
    st = (s.get('last') or {}).get('state') or {}
    return f"{st.get('gui_name')} / screen={st.get('screen')}"


def read(addr, size):
    r = post('/api/debug', {'op': 'read', 'addr': hex(addr), 'size': size})
    if not r.get('ok'):
        raise SystemExit(f'read {addr:#x} failed: {r}')
    return bytes.fromhex(r['hex'])


def registry_string(idx):
    import struct
    a, b, p = struct.unpack('<HHI', read(0xa32a990c + 8 * idx, 8))
    return p, read(p, 24)


def setting(sid):
    r = post('/api/debug', {'op': 'setting', 'setting': sid})
    return r


s = status()
print('1. phase:', s.get('phase'), '| error:', s.get('error'), '|', state(s))
if s.get('phase') != 'running':
    raise SystemExit('not running')
print('   patch audit:', json.dumps(s.get('patch', {}).get('blocks', [{}])[0].get('patches') if s.get('patch') else None),
      'patches,', json.dumps(s.get('patch', {}).get('bytes') if s.get('patch') else None), 'bytes')

p, head = registry_string(0x62f)
name = head.split(b'\0')[0]
print(f'2. registry block 0x62f at {p:#010x}: name string = {name!r}   (stock OM-3: b"OM-3")')
try:
    r = post('/api/debug', {'op': 'call', 'fn': hex(0x618bba2f), 'frame': [0, 0]})
    print('   get_version() ->', r['regs']['d0'] if r.get('ok') else json.dumps(r)[:300], '  (stock OM-3: 0x1100)')
except Exception as e:
    print('   get_version() call failed:', e)

print('3. start position:', state(settle()), '| png bytes:', shot('01-start'))
key('ok')
s = settle()
print('   after OK:', state(s), '| png bytes:', shot('02-after-ok'))

print('4. stepping the tile cursor (sub dial, +1) and reading setting 111 (picture mode) each step')
for i in range(1, 9):
    dial(1)
    s = status()
    try:
        v = setting(111).get('setting', {}).get('value')
    except Exception as e:
        v = f'err {e}'
    n = shot('03-step%d' % i)
    print(f'   step {i}: {state(s)} | 111 = {v} | png bytes: {n}')
print('5. log tail:')
try:
    log = get('/api/log?after=0')
    items = log if isinstance(log, list) else log.get('items') or log.get('entries') or []
    for it in items[-12:]:
        print('   ', json.dumps(it)[:200])
except Exception as e:
    print('   (log not read:', e, ')')
