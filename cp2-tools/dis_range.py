"""Print a linear-disassembly address range.   python dis_range.py <lo> <hi> [grep-regex]"""
import re, sys
lo, hi = int(sys.argv[1], 16), int(sys.argv[2], 16)
pat = re.compile(sys.argv[3]) if len(sys.argv) > 3 else None
LINE = re.compile(r'^\s*([0-9a-f]+):\s+((?:[0-9a-f]{2} ?)+)\s*(\S+)\s*(.*)$')
for ln in open('dis-gui.txt', errors='replace'):
    m = LINE.match(ln)
    if not m:
        continue
    a = int(m.group(1), 16)
    if lo <= a < hi:
        s = '%s  %-8s %s' % (m.group(1), m.group(3), m.group(4).split('#')[0].strip())
        if pat is None or pat.search(s):
            print(s)
