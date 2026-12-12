"""Client for an om-emu play server's live debug route (stage 0).  Thin wrapper over cp2-tools/om.py.

    import omdbg; d = omdbg.Dbg(8903, 'cp8903')
    d.setting(111)                      -> value
    d.settings([111, 902, 967])         -> {id: value}
    d.call(0x603e6402, d0=111)          -> dict of the `call` answer (regs.d0 = the function's return)
    d.read(addr, n)                     -> bytes
    d.probe(pcs=[...], mem=[...]) / d.hits() / d.detach()
Addresses are run-time.  Nothing here writes memory; `call` runs firmware code as it is (a setter called through it writes).
"""
import json
import os
import sys
import urllib.error

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'cp2-tools'))
import om                                    # noqa: E402

GETTER = {'e143': 0x603e5bc8, 'e146': 0x603e63fb, 'e147': 0x603f0111}


class Dbg:
    def __init__(self, port, token, body='e146'):
        self.c = om.Client(port, token)
        self.port, self.token, self.body = port, token, body

    def state(self):
        s = self.c.status()
        last = s.get('last') or {}
        rec = last.get('record') or {}
        return {'phase': s.get('phase'), 'error': s.get('error'), 'gui': rec.get('state_after') or (last.get('state') or {}).get('gui_name'),
                'seq': s.get('frame_seq'), 'queue': s.get('queue'), 'last_input': last.get('input')}

    def dbg(self, body, timeout=280):
        try:
            return self.c.dbg(body, timeout)
        except urllib.error.HTTPError as e:
            return {'ok': False, 'http': e.code, 'error': e.read().decode('utf-8', 'replace')[:400]}

    def setting(self, sid, read=True):
        r = self.dbg({'op': 'setting', 'setting': sid, 'read': read})
        if not r.get('ok'):
            return r
        return r['setting']['value'] if read else r['setting']

    def settings(self, ids):
        return {i: self.setting(i) for i in ids}

    def call(self, fn, limit=200000, frame=None, **regs):
        """`frame` is the CALL's [mask, size]; the emulator reads it from the image's call sites when they agree, else give it"""
        q = {'op': 'call', 'fn': hex(fn), 'regs': {k: (v if isinstance(v, int) else v) for k, v in regs.items()}, 'limit': limit}
        if frame is not None:
            q['frame'] = list(frame)
        r = self.dbg(q)
        if r.get('ok'):
            r = r.get('result', r)
        return r

    def get(self, sid):
        """the settings getter through `call` (what the firmware's own code runs)"""
        r = self.call(GETTER[self.body], d0=sid, limit=100000, frame=(0, 4))
        try:
            return r['regs']['d0'] if isinstance(r['regs']['d0'], int) else int(r['regs']['d0'], 16)
        except Exception:
            return r

    def read(self, addr, n):
        r = self.dbg({'op': 'read', 'addr': hex(addr), 'size': n})
        return bytes.fromhex(r['hex']) if r.get('ok') else r

    def u32s(self, addr, n):
        b = self.read(addr, 4 * n)
        return [int.from_bytes(b[i:i + 4], 'little') for i in range(0, len(b), 4)] if isinstance(b, bytes) else b

    def write(self, addr, hexdata):
        return self.dbg({'op': 'write', 'addr': hex(addr), 'hex': hexdata})

    def probe(self, pcs=(), mem=(), stack=None):
        q = {'op': 'probe', 'pcs': [hex(p) if isinstance(p, int) else p for p in pcs], 'mem': list(mem)}
        if stack is not None:
            q['stack'] = stack
        return self.dbg(q)

    def hits(self, limit=10000):
        return self.dbg({'op': 'hits', 'limit': limit})

    def detach(self):
        return self.dbg({'op': 'detach'})

    def tasks(self):
        return self.dbg({'op': 'tasks'})

    def keys(self):
        return self.c._get('/api/controls')


if __name__ == '__main__':
    port, token = int(sys.argv[1]), sys.argv[2]
    body = sys.argv[3] if len(sys.argv) > 3 else 'e146'
    d = Dbg(port, token, body)
    print(json.dumps(d.state()))
    ids = [int(x) for x in sys.argv[4].split(',')] if len(sys.argv) > 4 else []
    print('settings:', d.settings(ids))
