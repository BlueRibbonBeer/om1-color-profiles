"""Where the tone-control settings (382/383/690) and their GENERAL twins (885..887) are used: tables and code (both bodies)."""
import struct, sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'stage0-tools'))
import fwidx
B = fwidx.BASE
IDS = (382, 383, 690, 885, 886, 887)
for name, path in (('e146', 'out-fs1/e143port-patched.bin'), ('e147', 'e147/blk00000000.OE.0100.bin')):
    b = open(path, 'rb').read()
    im = fwidx.Img(name)
    print('=====', name)
    def hits(pat):
        out, o = [], b.find(pat)
        while o >= 0:
            out.append(o); o = b.find(pat, o + 1)
        return out
    for label, pat in (('u16 885,886,887', struct.pack('<3H', 885, 886, 887)), ('u32 885,886,887', struct.pack('<3I', 885, 886, 887)),
                       ('u16 382,383', struct.pack('<2H', 382, 383)), ('u32 382,383', struct.pack('<2I', 382, 383)), ('u16 383,690', struct.pack('<2H', 383, 690)), ('u32 383,690', struct.pack('<2I', 383, 690))):
        h = hits(pat)
        print('  %-16s %d hit(s): %s' % (label, len(h), ' '.join('%x' % (B + x) for x in h[:10])))
    getter = {'e146': 0x603e63fb, 'e147': 0x603f039d}[name]
    for fn, what in ((getter, 'getter'),):
        for s in im.callers(fn):
            i = im.index(s)
            if i <= 0: continue
            r = im.t[i - 1]; a, b0 = int(r['addr']), int(r['b0'])
            if b0 == 0x2c: v = struct.unpack_from('<H', b, a + 1 - B)[0]
            elif b0 == 0x80: v = b[a + 1 - B]
            else: continue
            if v in IDS:
                e = im.entry(s)
                print('     %s(%d) at %x in function %x' % (what, v, s, e or 0))
