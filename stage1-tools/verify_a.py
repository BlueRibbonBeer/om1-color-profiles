"""Minimal om-emu navigation & settings helper shared by verify_ccwheel_5p.py and verify_ccwheel_b.py."""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'stage0-tools'))
import omdbg

ORDER = [7, 0, 1, 2, 5, 3, 6, 28, 21, 29, 30, 9, 31, 32] + list(range(11, 54)) + [61, 62, 54, 55, 56, 57, 58, 59, 63]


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
        self.c.key(k)
        time.sleep(2.2)
        self.c.settle(max_s=5)
        time.sleep(0.5)

    def goto_pm(self):
        """State-driven: reach the Picture Mode page from wherever the instance is."""
        for _ in range(8):
            phase, st = self.state()
            if st and 'DIRECT_PICTUREMODE' in st:
                return True
            self.key('ok' if st and 'SS_MENU' in st and 'DIRECT' not in st else 'menu')
        return False

    def select(self, v, limit=80):
        """Turn the dial until the picture mode reads v; return detent count or -1."""
        cur = self.d.setting(111)
        n = 0
        while cur != v and n < limit:
            i, j = ORDER.index(cur), ORDER.index(v)
            step = 1 if (i - j) % len(ORDER) < (j - i) % len(ORDER) else -1
            self.c.dial('sub', step)
            time.sleep(0.7)
            self.c.settle(max_s=3, still=2)
            n += 1
            new = self.d.setting(111)
            if new == cur:
                return -1
            cur = new
        return n if cur == v else -1

    def read(self, ids):
        return self.d.settings(ids)
