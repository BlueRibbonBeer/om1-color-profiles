"""Where do settings live? Follow the reader's dispatch (source 0, part 0) in the running instance.

    python -u -I celladdr.py <port> <token>

reader 0x603e94a4: a0 = sid (d2), d0 = source (extbu) * 12 + table 0x60a094ac, part d1 * 4 -> handler.
"""
import struct
import sys

sys.path.insert(0, '../stage0-tools')
import omdbg

d = omdbg.Dbg(int(sys.argv[1]), sys.argv[2], 'e146')


def u32(a):
    b = d.read(a, 4)
    return struct.unpack('<I', b)[0] if isinstance(b, bytes) else b


T = 0x60a094ac
for src in range(2):
    print('source %d handlers:' % src, ' '.join('0x%08x' % (u32(T + src * 12 + 4 * p) or 0) for p in range(3)))
h = u32(T) or 0
print('read handler bytes @0x%08x:' % h, (d.read(h, 64) or b'').hex(' '))
