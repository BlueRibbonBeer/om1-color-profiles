"""Find 43x44-byte preset tables (creative presets) in the decoded main block by structural scoring.
    python -I findpresets.py [main-block]
A record: +0 family(<=124) +1 small +2/+4/+6 u16 small +8..+13 small bytes +14..+37 twelve u16 (|v|<=64) +38..+43 small bytes.
"""
import sys, os, struct
p = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'out-fs1', 'e14p-base-main.bin')
data = open(p, 'rb').read()
B = 0x60021020
N, S = 43, 44

def ok_rec(r):
    if r[0] > 124 or r[1] > 40: return False
    if any(struct.unpack_from('<H', r, o)[0] > 2000 for o in (2, 4, 6)): return False
    if any(r[o] > 64 for o in range(8, 14)): return False
    for o in range(14, 38, 2):
        v = struct.unpack_from('<h', r, o)[0]
        if v > 64 or v < -64: return False
    return all(r[o] <= 64 for o in range(38, 44))

best = []
n = len(data)
o = 0
# quick prefilter: positions where 3 consecutive stride-44 records pass
i = 0
while i < n - N * S:
    r0 = data[i:i + S]; r1 = data[i + S:i + 2 * S]; r2 = data[i + 2 * S:i + 3 * S]
    if ok_rec(r0) and ok_rec(r1) and ok_rec(r2):
        cnt = 0
        fams = []
        for k in range(N):
            r = data[i + k * S:i + (k + 1) * S]
            if not ok_rec(r): break
            cnt += 1; fams.append(r[0])
        if cnt >= 20:
            nz = sum(1 for f in fams if f != 0)
            best.append((cnt, nz, i + B, fams))
        i += S
    else:
        i += 1
best.sort(key=lambda t: (-t[0], -t[1]))
print('candidates:', len(best))
for cnt, nz, a, fams in best[:40]:
    print('%08x: %d ok records, %d nonzero families; families=%s' % (a, cnt, nz, fams))
