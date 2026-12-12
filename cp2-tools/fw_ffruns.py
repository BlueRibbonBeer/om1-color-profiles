"""List the runs of 0xFF (unused space) in decoded firmware blocks.

    python -I fw_ffruns.py [--min 256] [--show 14] <block.bin> <base_hex> [<block.bin> <base_hex> ...]
Prints, per image, how many runs there are of at least --min bytes, their total size and the largest --show ones
with runtime addresses.  Whether a run is loaded on the camera is a separate question (section table / loader).
"""
import re
import sys

opts = {'--min': 256, '--show': 14}
args = sys.argv[1:]
pos = []
while args:
    if args[0] in opts:
        opts[args[0]] = int(args[1], 0)
        args = args[2:]
    else:
        pos.append(args.pop(0))
pairs = [(pos[i], int(pos[i + 1], 16)) for i in range(0, len(pos) - len(pos) % 2, 2)]
for path, base in pairs:
    img = open(path, 'rb').read()
    runs = sorted(((m.start(), m.end() - m.start()) for m in re.finditer(rb'\xff{%d,}' % opts['--min'], img)), key=lambda r: -r[1])
    print('%s: %d FF runs >= %d B, %d bytes total; largest:' % (path.replace('\\', '/').split('/')[-1], len(runs), opts['--min'], sum(r[1] for r in runs)))
    for o, n in runs[:opts['--show']]:
        print('   @%x %d B' % (o + base, n))
