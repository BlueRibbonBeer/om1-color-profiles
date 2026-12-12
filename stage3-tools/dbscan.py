import os, struct, sys
p = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'out-fs1', 'e14p-base-main.bin')
data = open(p, 'rb').read(); B = 0x60021020
start = 0x60602b28
# walk backwards in 20-byte steps and forwards, decoding {u16 id, u16 key, u32 allowed, u32 values, u16 nbytes, u16 esize, u8 x, u8 type}
def rec(a):
    return struct.unpack_from('<HHIIHHBB2x', data, a - B)
rows = []
a = start
while a > start - 20 * 700:
    r = rec(a)
    rows.append((a, r))
    a -= 20
rows.reverse()
a = start + 20
while a < start + 20 * 120:
    rows.append((a, rec(a))); a += 20
def show(a, r, listing=True):
    id_, key, allowed, values, nbytes, esize, x, typ = r
    n = nbytes // esize if esize else 0
    s = '@%08x id %d key %d allowed %08x values %08x bytes %d elem %d type %d' % (a, id_, key, allowed, values, nbytes, esize, typ)
    if listing and esize in (1, 2, 4) and 0 < n <= 64 and 0x60021020 <= allowed:
        fmt = {1: '<B', 2: '<H', 4: '<I'}[esize]
        try:
            s += ' | allowed: ' + ' '.join(str(struct.unpack_from(fmt, data, allowed - B + esize * k)[0]) for k in range(n))
        except Exception as e:
            s += ' | (allowed unreadable)'
    print(s)
want = set(int(x) for x in sys.argv[1:])
for a, r in rows:
    if r[0] in want:
        show(a, r)
