"""stage 1 verification in the emulator (numbers only): the new build against the cp2 build.

    python -I verify_a.py <port new> <token new> <port cp2> <token cp2> [--skip-ref]

1. both instances: open the Picture Mode page; walk stock modes and read the effective settings: the two builds must
   agree (the hook does nothing for them while nothing was left behind);
2. the new build: select each of the six new modes and read the effective settings: each must equal what the mode's
   table says (build.py's tables(): the set's current value, read on the same instance); the tone control is not touched;
3. the new build: leave the profiles for stock modes: the effective settings the stock refresh never writes are back
   at their stock defaults (build.STOCK_DEFAULT); going back into a profile applies it again.
The dial is turned one detent per input and the picture mode read back after each (multi-detent inputs get merged).
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'stage0-tools'))
import omdbg
import build

ORDER = [7, 0, 1, 2, 5, 3, 6, 28, 21, 29, 30, 9, 31, 32] + list(range(11, 54)) + [61, 62, 54, 55, 56, 57, 58, 59, 63]   # cp2's tile order (+ = toward Vivid)
STOCK = [7, 8, 59, 105, 306, 130, 131, 1778, 393, 394, 395, 423, 424, 591, 592, 664, 665, 396, 866]            # what the stock caller writes
TABS = build.tables()
EFF = sorted({e for _, t in TABS for _, e in t})
LEFT = sorted(build.STOCK_DEFAULT)                                                                             # what a profile leaves behind
TONE = list(build.TONE)
IDS = sorted(set(STOCK) | set(EFF) | set(LEFT) | set(TONE))
SRCS = sorted({s for _, t in TABS for s, _ in t if s})


def lo16(v):
    return v & 0xFFFF


class Inst:
    def __init__(self, port, tok):
        self.d = omdbg.Dbg(port, tok, 'e146')
        self.c = omdbg.om.Client(port, tok)

    def wait(self):
        t0 = time.time()
        while time.time() - t0 < 180:
            try:
                if self.d.c.status().get('phase') == 'running':
                    return True
            except Exception:
                pass
            time.sleep(4)
        return False

    def state(self):
        try:
            s = self.d.c.status()
            return s.get('phase'), ((s.get('last') or {}).get('record') or {}).get('state_after')
        except Exception as e:
            return 'no answer (%s)' % type(e).__name__, None

    def key(self, k):
        self.c.key(k); time.sleep(2.2); self.c.settle(max_s=5); time.sleep(0.5)

    def goto_pm(self):
        """state-driven: reach the Picture Mode page from wherever the instance is; -> True when the firmware reports the page"""
        for _ in range(8):
            phase, st = self.state()
            if st and 'DIRECT_PICTUREMODE' in st:
                return True
            self.key('ok' if st and 'SS_MENU' in st and 'DIRECT' not in st else 'menu')
        return False

    def select(self, v, limit=80):
        """turn the dial until the picture mode reads v; -> the number of detents, or -1"""
        cur = self.d.setting(111)
        n = 0
        while cur != v and n < limit:
            i, j = ORDER.index(cur), ORDER.index(v)
            step = 1 if (i - j) % len(ORDER) < (j - i) % len(ORDER) else -1
            self.c.dial('sub', step); time.sleep(0.7); self.c.settle(max_s=3, still=2); n += 1
            new = self.d.setting(111)
            if new == cur:
                return -1
            cur = new
        return n if cur == v else -1

    def read(self, ids):
        return self.d.settings(ids)

    def profile_errors(self, v):
        """on picture mode v (54..59): the effective settings against the mode's table, and the stock-written ones against their defaults"""
        table = TABS[v - 54][1]
        vals = self.read(IDS + SRCS)
        exp = {e: (0 if s == 0 else vals[s]) for s, e in table}
        bad = {e: (vals[e], exp[e]) for e in exp if lo16(vals[e]) != lo16(exp[e])}
        other = {i: vals[i] for i in STOCK if i not in EFF and vals[i] != (1 if i == 105 else 0)}
        return vals, bad, other

    def restore_errors(self):
        vals = self.read(LEFT)
        return vals, {i: (vals[i], build.STOCK_DEFAULT[i]) for i in LEFT if vals[i] != build.STOCK_DEFAULT[i]}


def main(argv):
    a = Inst(int(argv[0]), argv[1])
    ref = None if '--skip-ref' in argv else Inst(int(argv[2]), argv[3])
    fails = []
    part3 = '--part3' in argv
    if not a.wait():
        print('the new build did not come up: %s' % (a.state(),)); return 1
    print('new build up: %s' % (a.state(),))
    if part3:
        print('(parts 1 and 2 skipped: --part3)')
    else:
        vals, d = a.restore_errors()
        print('fresh instance, the effective settings the stock refresh never writes: %s -> %s' % (
            {i: vals[i] for i in LEFT if vals[i]}, 'at their stock defaults' if not d else 'NOT at their stock defaults %s' % d))
        if d:
            fails.append('fresh instance: %s' % d)
    if not a.goto_pm():
        print('the new build did not reach the Picture Mode page: %s' % (a.state(),)); return 1
    if part3:
        ref = None
    if ref is not None:
        ref.wait()
        if not ref.goto_pm():
            print('cp2 did not reach the Picture Mode page: %s' % (ref.state(),)); return 1
        print('--- 1. stock modes: new build vs cp2 ---')
        for v in (1, 0, 2, 3, 21, 63):
            na, nr = a.select(v), ref.select(v)
            va, vr = a.read(IDS), ref.read(IDS)
            d = {i: (va[i], vr[i]) for i in IDS if va[i] != vr[i]}
            print('   mode %2d (dial %s / %s): %s%s' % (v, na, nr, 'SAME' if not d and na >= 0 and nr >= 0 else 'DIFFERENT', '' if not d else ' %s' % d))
            if d or na < 0 or nr < 0:
                fails.append('stock mode %d: %s (dial %s / %s)' % (v, d, na, nr))
    print('--- 2. the six new modes on the new build: effective settings against the tables ---')
    for k, (title, table) in enumerate(TABS if not part3 else []):
        v = 54 + k
        n = a.select(v)
        vals, bad, other = a.profile_errors(v)
        print('   %2d %-22s dial %2d: %s%s%s' % (v, title, n, 'OK' if not bad and not other and n >= 0 else 'WRONG',
                                               '' if not bad else '  effective (got, expected): %s' % bad, '' if not other else '  stock-written not default: %s' % other))
        print('        sectors 909..920: %s | 7 %d, 8 %d, 130 %d, 131 %d, 974 %d, 984 %d, 988 %d | tone 383/690/382 (not written): %s' % (
            [vals[i] for i in range(909, 921)], vals[7], vals[8], vals[130], vals[131], vals[974], vals[984], vals[988], [vals[i] for i in TONE]))
        if bad or other or n < 0:
            fails.append('mode %d: %s %s' % (v, bad, other))
    print('--- 3. leaving the profiles, coming back ---')
    for v, title, kind in ((63, 'ART 16 after Monochrome Profile 3', 'stock'), (59, 'Monochrome Profile 3 again', 'profile'), (53, 'the mode before Color Profile 1', 'stock'),
                           (54, 'Color Profile 1', 'profile'), (55, 'Color Profile 2', 'profile'), (2, 'Muted', 'stock'), (56, 'Color Profile 3', 'profile'), (1, 'Natural', 'stock')):
        n = a.select(v)
        if kind == 'stock':
            vals, d = a.restore_errors()
            print('   %-36s dial %2d: %s%s' % (title, n, 'RESTORED (the stock defaults)' if not d and n >= 0 else 'NOT RESTORED', '' if not d else ' %s' % d))
            if d or n < 0:
                fails.append('%s: %s' % (title, d))
        else:
            vals, bad, other = a.profile_errors(v)
            print('   %-36s dial %2d: %s%s' % (title, n, 'the profile is applied again' if not bad and not other and n >= 0 else 'WRONG', '' if not bad else ' %s' % bad))
            if bad or other or n < 0:
                fails.append('%s: %s' % (title, bad))
    print('state: %s' % (a.state(),))
    print('RESULT: %s' % ('PASS' if not fails else 'FAIL'))
    for f in fails:
        print('   ' + str(f))
    return 0 if not fails else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
