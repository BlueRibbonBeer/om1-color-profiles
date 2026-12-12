import os, struct, sys
p = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'out-fs1', 'e14p-base-main.bin')
data = open(p, 'rb').read(); B = 0x60021020
for sid in (615, 616, 909, 111, 7):
    b = struct.pack('<H', sid); i = 0; shown = 0
    while shown < 6:
        i = data.find(b, i)
        if i < 0: break
        i += 1
        o = i - 1
        if o % 2 or o < 4: continue
        ptr = struct.unpack_from('<I', data, o + 4)[0]
        if 0x60500000 <= ptr < 0x60800000 and ptr % 4 == 0:
            id_, key, allowed, values, nbytes, esize, x, typ = struct.unpack_from('<HHIIHHBB2x', data, o)
            print('sid %d cand @%08x: id %d key %d allowed %08x values %08x bytes %d elem %d x %d type %d' % (sid, o + B, id_, key, allowed, values, nbytes, esize, x, typ))
            n = nbytes // esize if esize else 0
            if 0 < n <= 64 and esize in (1, 2, 4):
                fmt = {1: '<B', 2: '<H', 4: '<I'}[esize]
                print('     allowed (%d): %s' % (n, ' '.join(str(struct.unpack_from(fmt, data, allowed - B + esize * k)[0]) for k in range(n))))
            shown += 1
