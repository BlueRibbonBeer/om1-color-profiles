"""strscan.py <file> <min-len> <regex> ... : list printable strings matching any regex (case-insensitive) in a binary"""
import sys, re
f = sys.argv[1]; ml = int(sys.argv[2]); pats = [re.compile(p, re.I) for p in sys.argv[3:]]
data = open(f, 'rb').read()
n = 0; last = b''
for m in re.finditer(rb'[\x20-\x7e]{%d,}' % ml, data):
    s = m.group().decode('ascii', 'replace')
    if any(p.search(s) for p in pats):
        n += 1
        if n <= 80:
            print('%08x: %s' % (m.start(), s[:110]))
print('total %d matching strings in %s (%d bytes)' % (n, f, len(data)))
