"""meta.py <port> <token> <sid>... : read setting metadata (the settings service's handler+156: d0 = id, a1 = out) via the emulator's call op"""
import sys, struct
sys.path.insert(0, '../stage0-tools')
import omdbg
d = omdbg.Dbg(int(sys.argv[1]), sys.argv[2], 'e146')
def num(x): return int(x, 16) if isinstance(x, str) else x
r = d.call(0x60b7b75f, frame=(0, 4))
svc = num(r['regs']['a0']); tab = struct.unpack('<I', d.read(svc, 4))[0]
meta = struct.unpack('<I', d.read(tab + 156, 4))[0]
print('svc 0x%x handler table 0x%x meta fn 0x%x' % (svc, tab, meta))
buf = 0xa32e9700
for sid in (int(a) for a in sys.argv[3:]):
    d.write(buf, 'ff' * 16)
    res = d.call(meta, d0=sid, a1=buf, frame=(0, 4), limit=20000)
    b = d.read(buf, 16)
    vals = ' '.join('%d' % (v - 65536 if v > 32767 else v) for v in struct.unpack('<8H', b)) if isinstance(b, bytes) else b
    print('sid %d: out=%s | d0=%s d1=%s %s' % (sid, vals, num(res.get('regs', {}).get('d0')), num(res.get('regs', {}).get('d1')), (res.get('error') or '')[:100]))
