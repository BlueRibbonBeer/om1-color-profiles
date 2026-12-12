#!/usr/bin/env python3
"""Second look at the E147-on-E143 port instance: what the firmware says it is, and the editor screens.

    python -I verify_port2.py PORT TOKEN OUTDIR

Reads the firmware's own name string and version through the registry / a call, then walks from
where the tile page is (Color Profile 1 selected) into the picture-mode editor and saves a
frame after each input.
"""
import json
import struct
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
    (outdir / name).write_bytes(b)
    return len(b)


def key(kid, hold=0.12):
    post('/api/input', {'type': 'key', 'id': kid, 'action': 'down'})
    time.sleep(hold)
    post('/api/input', {'type': 'key', 'id': kid, 'action': 'up'})
    s = settle()
    time.sleep(0.4)
    return settle()


def read(addr, size):
    r = post('/api/debug', {'op': 'read', 'addr': hex(addr), 'size': size})
    if not r.get('ok'):
        raise SystemExit(f'read {addr:#x} failed: {r}')
    return bytes.fromhex(r['hex'])


print('phase:', status().get('phase'))
a, b, p = struct.unpack('<HHI', read(0xa32a990c + 8 * 0x62f, 8))
name = read(p, 24).split(b'\0')[0]
print(f'registry block 0x62f (the body name the firmware hands out): {name!r} at {p:#010x}, size {b}   (stock OM-3: OM-3)')
print('name table 1 at 0x60095aa4:', read(0x60095aa4, 8), '  padded name at 0x600a7354:', read(0x600a7354, 8))
for frame in ([0, 4], [0, 0], (0, 4)):
    try:
        r = post('/api/debug', {'op': 'call', 'fn': hex(0x618bba2f), 'frame': list(frame)})
        ok = r.get('ok')
        res = r.get('result') if ok else (r.get('error') or {}).get('message', '')
        print(f'get_version() frame={frame}: ok={ok} -> {str(res)[:260]}')
        if ok:
            break
    except Exception as e:
        print('call failed', frame, e)
# the code itself: the getter's bytes and the validator's first compare
print('get_version bytes at 0x618bba2f:', read(0x618bba2f, 6).hex(), '(2c0019de0000 = mov 0x1900,d0 ; retf)')
print('validator entry compare at 0x6106c668:', read(0x6106c668, 4).hex(), '(fac83014 = cmp 0x1430,d0)')

print('--- walking into the editor (frame saved after each input)')
print('now:', 'png', shot('10-before.png'))
print('OK  :', 'png', shot('11-ok.png'))
print('DOWN:', 'png', shot('12-down.png'))
print('DOWN:', 'png', shot('13-down.png'))
print('DOWN:', 'png', shot('14-down.png'))
