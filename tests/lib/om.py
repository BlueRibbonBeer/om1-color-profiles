"""Small client for an om-emu play server's HTTP API + live debug route.

    import om; c = om.Client(8904, 'base8904')
    c.key('menu'); c.frame('shot'); c.dbg({'op': 'state'})
"""
import json
import time
import urllib.request

import os
# where scripts save frames / hit logs: OMS_SHOTS, else a `shots` folder beside this file
WIN = os.environ.get('OMS_SHOTS') or os.path.join(os.path.dirname(os.path.abspath(__file__)), 'shots')


class Client:
    def __init__(self, port, token, host='127.0.0.1'):
        self.u = 'http://%s:%d' % (host, port)
        self.h = {'x-token': token}

    def _get(self, path, timeout=30, raw=False):
        q = urllib.request.Request(self.u + path, headers=self.h)
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(q, timeout=timeout) as r:
            b = r.read()
        return b if raw else json.loads(b)

    def _post(self, path, body, timeout=120):
        data = json.dumps(body).encode()
        h = dict(self.h); h['Content-Type'] = 'application/json'
        q = urllib.request.Request(self.u + path, data=data, headers=h, method='POST')
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(q, timeout=timeout) as r:
            return r.read()

    def status(self):
        return self._get('/api/status?after=0')

    def frame(self, name=None, raw=False):
        b = self._get('/api/frame?after=0', raw=True, timeout=60)
        if name:
            open('%s/%s.png' % (WIN, name), 'wb').write(b)
        return b

    def inp(self, body):
        return self._post('/api/input', body)

    def key(self, kid, hold=0.12):
        self.inp({'type': 'key', 'id': kid, 'action': 'down'})
        time.sleep(hold)
        self.inp({'type': 'key', 'id': kid, 'action': 'up'})

    def dial(self, did, n):
        self.inp({'type': 'dial', 'id': did, 'detents': n})

    def power(self, v):
        self.inp({'type': 'control', 'op': 'power', 'value': v})

    def dbg(self, body, timeout=300):
        r = self._post('/api/debug?timeout=280', body, timeout=timeout)
        return json.loads(r)

    def read(self, addr, size):
        r = self.dbg({'op': 'read', 'addr': hex(addr), 'size': size})
        return bytes.fromhex(r['hex']) if r.get('ok') else r

    def u32(self, addr):
        return int.from_bytes(self.read(addr, 4), 'little')

    def state(self):
        s = self.status()
        st = (s.get('last') or {}).get('state') or {}
        return s.get('phase'), st.get('gui_name'), s.get('error')

    def settle(self, max_s=8.0, still=3):
        """Wait until the published frame number has stopped advancing (the page finished repainting)."""
        t0 = time.time()
        last, same = None, 0
        while time.time() - t0 < max_s:
            s = self.status()
            q, f = s.get('queue'), s.get('frame_seq')
            if q == 0 and f == last:
                same += 1
                if same >= still:
                    return f
            else:
                same = 0
            last = f
            time.sleep(0.25)
        return last

    def steps(self, n, did='sub'):
        """Move the tile cursor n detents one input at a time (multi-detent inputs get coalesced)."""
        for _ in range(abs(n)):
            self.dial(did, 1 if n > 0 else -1)
            self.settle()
            time.sleep(0.3)

    def wait_running(self, n=60):
        for _ in range(n):
            try:
                s = self.status()
                if s.get('phase') == 'running':
                    return s
            except Exception:
                pass
            time.sleep(1)
        return None
