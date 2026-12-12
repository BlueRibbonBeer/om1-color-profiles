#!/usr/bin/env python3
"""A setting's descriptor records in the settings DB (stage 0; read-only).

Record (docs/om1-settings-spec.md section 2): {u16 id, u16 key, u32 *allowed, u32 *values or 0, u16 bytes, u16 element
size, u8, u8 type}; type 6 = group.  The getter returns values[index of raw in allowed] when the record has a value
table, else raw; an id with several records resolves to its first in table order (the keyed lookup matches +2).

    python -I desc.py <main block> <id>[,<id>...] [--list]      records; --list also prints the allowed list and the value table
    python -I desc.py <main block> --db                          the DB's extent and record count (by the id-111 record's neighbours)
"""
import struct
import sys

BASE = 0x60021020


def u16(b, o):
    return struct.unpack_from('<H', b, o)[0]


def u32(b, o):
    return struct.unpack_from('<I', b, o)[0]


def okptr(b, p):
    return BASE <= p < BASE + len(b) and (p - BASE) % 4 == 0


def record(b, o):
    # 20 bytes: id, key, *allowed, *values, bytes, element size (+14), u8, type (+17), 2 pad
    id_, key, allowed, values, nbytes, esize, x, typ = struct.unpack_from('<HHIIHHBB2x', b, o)
    if not okptr(b, allowed) or (values and not okptr(b, values)) or not 1 <= esize <= 4 or nbytes % esize or typ > 8:
        return None
    return dict(id=id_, key=key, allowed=allowed, values=values, nbytes=nbytes, esize=esize, type=typ)


def find(b, want):
    out = []
    pat = struct.pack('<H', want)
    o = b.find(pat)
    while o >= 0:
        if o % 2 == 0:
            r = record(b, o)
            if r and r['id'] == want:
                out.append((BASE + o, r))
        o = b.find(pat, o + 1)
    return out


def show(b, addr, r, listing):
    n = r['nbytes'] // r['esize']
    fmt = {1: '<B', 2: '<H', 4: '<I'}[r['esize']]
    allowed = [struct.unpack_from(fmt, b, r['allowed'] - BASE + r['esize'] * i)[0] for i in range(n)]
    vals = [u32(b, r['values'] - BASE + 4 * i) for i in range(n)] if r['values'] else None
    print('record 0x%08x: id %d key %d allowed 0x%08x values %s bytes %d elem %d type %d' % (
        addr, r['id'], r['key'], r['allowed'], '0x%08x' % r['values'] if r['values'] else 'none', r['nbytes'], r['esize'], r['type']))
    if listing:
        print('   allowed (%d): %s' % (n, ' '.join(str(v) for v in allowed)))
        if vals:
            print('   values   (%d): %s' % (n, ' '.join(str(v) for v in vals)))
            print('   raw -> value: ' + ', '.join('%d->%d' % (a, v) for a, v in zip(allowed, vals) if a != v))


def main(argv):
    b = open(argv[0], 'rb').read()
    listing = '--list' in argv
    if '--db' in argv:
        hits = find(b, 111)
        for addr, r in hits:
            o = addr - BASE
            lo = o
            while record(b, lo - 20):
                lo -= 20
            hi = o
            while record(b, hi + 20):
                hi += 20
            print('DB containing id 111: 0x%08x..0x%08x, %d records of 20 bytes' % (BASE + lo, BASE + hi + 20, (hi + 20 - lo) // 20))
        return
    for x in [a for a in argv[1:] if not a.startswith('--')]:
        for want in (int(t) for t in x.split(',')):
            hits = find(b, want)
            if not hits:
                print('id %d: no record' % want)
            for addr, r in hits:
                show(b, addr, r, listing)


if __name__ == '__main__':
    main(sys.argv[1:])
