"""dbfind.py: find setting DB descriptor records holding id 615 (and 909) in the base main block"""
import os, struct, sys
p = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'out-fs1', 'e14p-base-main.bin')
data = open(p, 'rb').read(); B = 0x60021020
for sid in (615, 909):
    for w in (4, 2):
        b = sid.to_bytes(w, 'little'); i = 0; n = 0
        while True:
            i = data.find(b, i)
            if i < 0: break
            if i % 4 == 0 and 0x60000000 <= i + B < 0x62000000:
                ctx = data[i - 16:i + 32]
                # descriptor-like: neighbours look like ids or pointers
                nb = struct.unpack('<12I', ctx)
                ids = sum(1 for x in nb[4:] if 0 < x < 1100)
                if ids >= 2:
                    n += 1
                    if n <= 12:
                        print('sid %d w%d @%08x: %s' % (sid, w, i + B, ' '.join('%d' % x if x < 1100 else '%08x' % x for x in nb)))
            i += 1
