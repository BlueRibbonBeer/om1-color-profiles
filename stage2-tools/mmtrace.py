"""stage 4: record the firmware's writes to a memory-mapped block while inputs run on the picture mode page of one mode.
A freshly started, blank instance is assumed.

    python -I mmtrace.py <port> <token> <mode> "<pre inputs>" "<traced inputs>" <from> <to> <out.jsonl> [interesting offsets, e.g. 0x624]
Prints every traced write to the interesting offsets (pc, cpu, address, value) and the last forty writes before the end.
"""
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'stage0-tools'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'cp2-tools'))
import omdbg

port, tok, mode = int(sys.argv[1]), sys.argv[2], int(sys.argv[3])
pre, traced = sys.argv[4], sys.argv[5]
lo, hi = int(sys.argv[6], 16), int(sys.argv[7], 16)
outp = sys.argv[8]
want = {int(x, 16) for x in sys.argv[9].split(',')} if len(sys.argv) > 9 else set()
d = omdbg.Dbg(port, tok, 'e146')
c = omdbg.om.Client(port, tok)


def gui():
    s = c.status()
    if s.get('phase') != 'running':
        return 'PHASE %s %s' % (s.get('phase'), str(s.get('error'))[:160])
    return ((s.get('last') or {}).get('record') or {}).get('state_after') or '?'


def one(cc, act):
    if act.startswith('key:'):
        cc.key(act[4:])
    elif act.startswith('sub:'):
        cc.dial('sub', int(act[4:]))
    elif act.startswith('main:'):
        cc.dial('main', int(act[5:]))
    then = time.sleep
    then(1.8)
    cc.settle(max_s=5)
    then(0.4)


if gui() == '?':
    c.power(1); time.sleep(9); one(c, 'key:menu')
d.call(0x603e94bd, d0=0, d1=2, a0=111, a1=mode, frame=(0xA0, 12))
time.sleep(1.5)
for _ in range(4):
    for _ in range(6):
        g = gui()
        if 'DIRECT_PICTUREMODE' in g or 'MENU_DTL_SCP' in g or 'SS_MENU/' in g or 'SS_REC/' in g:
            one(c, 'key:menu')
        else:
            break
    one(c, 'key:menu')
    one(c, 'key:ok')
    if 'DIRECT_PICTUREMODE' in gui():
        break
print('mode %d: %s  111 = %s' % (mode, gui(), d.setting(111)))
for a in [x for x in pre.split(';') if x]:
    one(c, a)
subprocess.run(['wsl', '-u', 'root', '--', 'bash', '-c', 'rm -f /tmp/p0/mmio.jsonl; mkdir -p /tmp/p0'], check=True)
d.detach()
c.settle()
st = c.dbg({'op': 'state'})
assert st.get('ok') and st.get('state') == 'running', st
c.dbg({'op': 'halt'})
r = c.dbg({'op': 'trace', 'mmio': '/tmp/p0/mmio.jsonl', 'format': 'jsonl',
           'filter': {'mmio': {'from': lo, 'to': hi, 'dir': 'w'}}})
print('trace:', json.dumps(r)[:400])
files = (r.get('files') or [])
try:
    for act in traced.split(';'):
        if not act:
            continue
        if act.startswith('key:'):
            c.inp({'type': 'key', 'id': act[4:], 'action': 'down'})
            r = c.dbg({'op': 'cont', 'maxMs': 250})
            c.inp({'type': 'key', 'id': act[4:], 'action': 'up'})
            r = c.dbg({'op': 'cont', 'maxMs': 2500})
        elif act.startswith('wait:'):
            r = c.dbg({'op': 'cont', 'maxMs': int(float(act[5:]) * 1000)})
        else:
            c.dial('sub' if act.startswith('sub:') else 'main', int(act.split(':')[1]))
            r = c.dbg({'op': 'cont', 'maxMs': 3000})
        print('%s: %s' % (act, json.dumps(r)[:300]))
        if not r.get('ok') or r.get('stop') not in ('halt', None):
            break
finally:
    r = c.dbg({'op': 'trace', 'off': True})
    print('trace off:', json.dumps(r)[:300])
    try:
        c.dbg({'op': 'resume'})
    except Exception as e:
        print('resume:', e)
s = c.status()
print('phase=%s' % s.get('phase'))
files = list(files.values()) if isinstance(files, dict) else files
data = b''
for f in (files if isinstance(files, list) else [files]):
    path = f if isinstance(f, str) else (f.get('path') if isinstance(f, dict) else None)
    if not path:
        continue
    data = subprocess.run(['wsl', '-u', 'root', '--', 'cat', path], capture_output=True).stdout
open(outp, 'wb').write(data)
lines = [json.loads(x) for x in data.decode('utf-8', 'replace').splitlines() if x.startswith('{')]
print('%s: %d writes' % (outp, len(lines)))
if lines:
    print('record keys:', sorted(lines[0].keys()))
    for i, x in enumerate(lines):
        a = x.get('addr') or x.get('offset')
        try:
            av = int(a, 16) if isinstance(a, str) else int(a)
        except Exception:
            continue
        if (av - lo) in want:
            print('%5d off 0x%04x %s' % (i, av - lo, json.dumps(x)[:260]))
    print('last writes:')
    for x in lines[-40:]:
        print('   ' + json.dumps(x)[:220])
