#!/usr/bin/env python3
"""Read a running om-emu instance's data-block registry (the 0x60062554 lookup table).

    python -I regdump.py PORT TOKEN IDX [IDX ...]        IDX = block index in hex (the id >> 4), e.g. 62f 5cf
    python -I regdump.py PORT TOKEN --scan                 list every non-empty entry

The registry lives in RAM at 0xa32a990c (E146/E147: 8-byte entries {u16, u16 size, ptr},
indexed by id >> 4; a second table at 0xa32b190c for the high range, count at 0xa32a9908).
For each entry the first bytes of the pointed-to block header are shown.
"""
import json
import struct
import sys
import urllib.request

BASE_LO = 0xa32a990c
BASE_HI = 0xa32b190c
COUNT = 0xa32a9908


class Client:
    def __init__(self, port, token):
        self.u = f'http://127.0.0.1:{port}'
        self.h = {'x-token': token}

    def post(self, path, body, timeout=120):
        h = dict(self.h)
        h['Content-Type'] = 'application/json'
        q = urllib.request.Request(self.u + path + '?timeout=100', data=json.dumps(body).encode(), headers=h, method='POST')
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(q, timeout=timeout) as r:
            return json.loads(r.read())

    def read(self, addr, size):
        r = self.post('/api/debug', {'op': 'read', 'addr': hex(addr), 'size': size})
        if not r.get('ok'):
            raise RuntimeError(r)
        return bytes.fromhex(r['hex'])


def main():
    port, token = int(sys.argv[1]), sys.argv[2]
    c = Client(port, token)
    n_hi = struct.unpack('<H', c.read(COUNT, 2))[0]
    print(f'high-range count: {n_hi:#x}')
    args = sys.argv[3:]
    if args[:1] == ['--scan']:
        hi = struct.unpack('<H', c.read(COUNT, 2))[0]
        lo = c.read(BASE_LO, 8 * 0x1000)
        n = 0
        for k in range(0x1000):
            a, b, p = struct.unpack_from('<HHI', lo, 8 * k)
            if p:
                print(f'  [{k:#05x}] a={a:#06x} size={b:#06x} ptr={p:#010x}')
                n += 1
        print(f'{n} non-empty low-range entries')
        return
    for x in args:
        k = int(x, 16)
        for name, base in (('lo', BASE_LO), ('hi', BASE_HI)):
            a, b, p = struct.unpack('<HHI', c.read(base + 8 * k, 8))
            if not p:
                continue
            head = c.read(p, 32)
            print(f'[{k:#05x}] {name}: a={a:#06x} size={b:#06x} ptr={p:#010x}')
            print('       header: ' + head.hex())
            if b:
                data = c.read(p + 4, min(b, 96))
                print(f'       data ({b} bytes; first {len(data)}): ' + data.hex())
                print('       ascii: ' + ''.join(chr(v) if 32 <= v < 127 else '.' for v in data))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
