import sys, re, struct
sys.path.insert(0, '../stage0-tools')
import omdbg
d = omdbg.Dbg(int(sys.argv[1]), sys.argv[2], 'e146')
def obj(sid):
    r = d.call(0x603f21af, d0=sid, limit=20000, frame=(0, 8))
    m = re.search(r'a0[^0-9a-f]*([0-9a-f]{8})', str(r))
    a = r.get('regs', {}).get('a0') if m is None else m.group(1)
    try:
        return int(a, 16) if isinstance(a, str) else a
    except Exception:
        return None
for sid in (615, 616, 909, 921, 7, 111):
    o = obj(sid)
    print('sid', sid, 'obj', hex(o) if isinstance(o, int) else o, str(o)[:120] if not isinstance(o, int) else '')
    if isinstance(o, int) and o > 0x1000:
        b = d.read(o, 64)
        if isinstance(b, bytes):
            print('   ', ' '.join('%08x' % x for x in struct.unpack('<16I', b)))
