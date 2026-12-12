#!/usr/bin/env python3
"""Status of an om-emu play instance.   python -I st.py PORT TOKEN"""
import json, sys, urllib.request
port, token = int(sys.argv[1]), sys.argv[2]
op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
def get(path):
    q = urllib.request.Request(f'http://127.0.0.1:{port}{path}', headers={'x-token': token})
    with op.open(q, timeout=30) as r:
        return json.loads(r.read())
s = get('/api/status?after=0')
last = s.get('last') or {}
st = last.get('state') or {}
print('phase:', s.get('phase'), '| error:', s.get('error'))
print('gui:', st.get('gui_name'), '| screen:', st.get('screen'), '| frame_seq:', s.get('frame_seq'))
print('keys in status:', sorted(s.keys()))
print('last input:', json.dumps(last)[:400])
