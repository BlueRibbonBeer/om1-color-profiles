"""Dump both 12B PM-page tables fully: {value, icon_id, shared_ptr} rows."""
import struct
import sys

data = open('E1439999.blk0.bin', 'rb').read()
BASE = 0x60021020
out = sys.stdout.write
def at(a): return a - BASE

for desc_site, T in ((0x614f0418, 0x614edb30), (0x6154c174, 0x61549c84)):
    out('=== table @%s (desc @%s) ===\n' % (hex(T), hex(desc_site)))
    o = at(T)
    ptrs = set()
    for k in range(40):
        v, icon, p = struct.unpack_from('<3I', data, o + 12 * k)
        ptrs.add(p)
        out('  [%2d] value=%3d icon=0x%08x ptr=%s\n' % (k, v, icon, hex(p)))
    out('  distinct row ptrs: %s\n' % [hex(p) for p in sorted(ptrs)])
    # rows 40..44 raw (anything after the sentinel row?)
    for k in range(40, 45):
        v, icon, p = struct.unpack_from('<3I', data, o + 12 * k)
        out('  [%2d] %08x %08x %08x\n' % (k, v, icon, p))
    out('')
