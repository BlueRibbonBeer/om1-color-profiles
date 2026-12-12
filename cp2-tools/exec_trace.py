"""Record an execution trace (every instruction with registers) for a pc window while inputs run.

    python exec_trace.py <port> <token> <from> <to> "<input;input;...>" [out.txt]
The trace file is written by the emulator (WSL side); this script copies it to out.txt (default shots/exec.jsonl)
and prints the path. Uses the debug API: halt -> trace -> cont slices -> trace off -> resume.
"""
import json
import subprocess
import sys
import time
import urllib.request

sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import om

port, token, lo, hi = int(sys.argv[1]), sys.argv[2], sys.argv[3], sys.argv[4]
inputs = sys.argv[5].split(';')
outp = sys.argv[6] if len(sys.argv) > 6 else om.WIN + '\\exec.txt'
c = om.Client(port, token)
c.settle()
st = c.dbg({'op': 'state'})
assert st.get('ok') and st.get('state') == 'running', st
c.dbg({'op': 'halt'})
r = c.dbg({'op': 'trace', 'exec': '/tmp/p0/exec.jsonl', 'format': 'jsonl', 'from': lo, 'to': hi})
print('trace:', json.dumps(r)[:400])
files = (r.get('files') or [])
try:
    for act in inputs:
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
        if not r.get('ok') or r.get('stop') != 'halt':
            print('cont:', json.dumps(r)[:300])
            break
finally:
    r = c.dbg({'op': 'trace', 'off': True})
    print('trace off:', json.dumps(r)[:300])
    c.dbg({'op': 'resume'})
files = list(files.values()) if isinstance(files, dict) else files
s = c.status()
print('phase=%s state=%s' % (s.get('phase'), (((s.get('last') or {}).get('record') or {}).get('state_after') or '?')[6:]))
for i, f in enumerate(files if isinstance(files, list) else [files]):
    path = f if isinstance(f, str) else (f.get('path') if isinstance(f, dict) else None)
    if not path:
        continue
    data = subprocess.run(['wsl', '-u', 'root', '--', 'cat', path], capture_output=True).stdout
    name = outp if i == 0 else outp.replace('.txt', '.%d.txt' % i)
    open(name, 'wb').write(data)
    print('%s: %d bytes, %d lines -> %s' % (path, len(data), data.count(b'\n'), name))
