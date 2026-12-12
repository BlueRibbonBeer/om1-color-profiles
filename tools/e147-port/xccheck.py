#!/usr/bin/env python3
"""Cross-check a built container against the files its blocks came from.

    python -I xccheck.py BUILT.BIN STOCK_E147.BIN REFERENCE_PORT.BIN OM1.BIN [--om3-blocks]

For the candidate (the default) every statement below must hold; --om3-blocks is for the variant that
keeps OM-3's own startup and SCPU blocks (then only the head/tail rule for blocks 3 and 5 changes).
"""
import hashlib
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'om-emu' / 'tools'))
import olyfw

args = [x for x in sys.argv[1:] if not x.startswith('--')]
om3blocks = '--om3-blocks' in sys.argv
built, e147, port, e143 = (Path(p) for p in args[:4])


def rawblocks(p):
    raw = p.read_bytes()
    bl, end = olyfw.walk(raw)
    assert end == len(raw), p
    return raw, [(raw[o:o + 32], raw[o + 32:o + 32 + hd['len']], raw[o + 32 + hd['len']:o + 64 + hd['len']], hd)
                 for o, hd, _ in bl]


braw, b = rawblocks(built)
_, s = rawblocks(e147)
_, r = rawblocks(port)
_, m = rawblocks(e143)
ok = True


def check(label, cond):
    global ok
    ok &= bool(cond)
    print(('PASS ' if cond else 'FAIL ') + label)


no_cks = lambda t: t[:0x1c] + b'\0\0\0\0' + t[0x20:]          # noqa: E731  (a tail without its checksum word)
same_layout = all((b[i][3][k], b[i][3]['len']) == (s[i][3][k], s[i][3]['len']) == (r[i][3][k], r[i][3]['len'])
                  for i in range(6) for k in ('load', 'flags'))

check('6 blocks, every checksum OK', len(b) == 6 and all(h['cksum_ok'] for *_, h in b))
check('load address, length and flags of every block: same as OM-3 stock and the reference port', same_layout)
check('every head byte-identical to the reference port\'s head',
      all(b[i][0] == r[i][0] for i in range(6) if not (om3blocks and i in (3, 5))))
check('every tail identical to the reference port\'s tail but for the checksum word',
      all(no_cks(b[i][2]) == no_cks(r[i][2]) for i in range(6) if not (om3blocks and i in (3, 5))))
check('main block head: model 1430, version 0x1900', b[0][3]['model'] == '1430' and b[0][3]['ver'] == 0x1900)
for n in (1, 2, 4):
    check(f'block {n}: body identical to OM-3 stock ({b[n][3]["len"]} bytes)', b[n][1] == s[n][1])
if om3blocks:
    for n in (3, 5):
        check(f'block {n}: OM-3 stock body; head = OM-3\'s own with the model field set to 1430',
              b[n][1] == s[n][1] and b[n][0] == s[n][0][:2] + b'\x1430' + s[n][0][4:])
else:
    check('block 3: head, body and tail identical to the reference port\'s startup/updater block',
          b[3][0] == r[3][0] and b[3][1] == r[3][1] and b[3][2] == r[3][2])
    check('block 5: head, body and tail identical to OM-1 v1.9\'s SCPU block', all(b[5][k] == m[5][k] for k in (0, 1, 2)))
    check('block 5: OM-1 v1.9\'s, OM-1 II\'s and the reference port\'s SCPU block are one and the same',
          m[5][0] == r[5][0] and m[5][1] == r[5][1] and m[5][2] == r[5][2])
check('block 0: the main block is OM-3\'s code, not the reference port\'s',
      olyfw.descramble(b[0][1]) != olyfw.descramble(r[0][1]))
diff = sum(x != y for x, y in zip(olyfw.descramble(b[0][1]), olyfw.descramble(s[0][1])))
check(f'block 0: decoded main block differs from OM-3 stock in {diff} bytes (the build says 77)', diff == 77)
print('file sha256      ', hashlib.sha256(braw).hexdigest())
print('main block sha256', hashlib.sha256(olyfw.descramble(b[0][1])).hexdigest())
print('ALL PASS' if ok else 'SOMETHING FAILED')
sys.exit(0 if ok else 1)
