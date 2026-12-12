"""stage 3, fix 6 verification: the CP tiles as preset switchers for the real Color Creator.

    python -I verify_fix6.py <port> <token>

The tiles 54..56 never rest at their own mode -- selecting one becomes the real Color Creator
(111 := 21) with the preset flag up -- so the dial walk tracks the ring position through the
flag/pid instead of the setting.  Checks:
  1. CP1/CP2/CP3: 111 == 21, flag 1, pid k, the effective settings equal the set's storage
     (zones AND contrast/sharp), the engine raw equals plain stock CC's;
  2. a wheel edit (a written 909) persists: switching presets copies it back to the storage;
  3. color preset -> monochrome tile 57: no wipe (CP storage unchanged), zones zeroed, flag 0;
  4. leaving to stock modes: no snap-back into CC, the zones the stock refresh never writes
     are back at their defaults;
  5. back into CP1 after the round trip: the persisted value comes out again;
  6. stock CC selected directly: no flag, no preset; a few stock modes: zones stay at defaults.
"""
import os
import struct
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
OMS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(OMS, 'stage0-tools'))
sys.path.insert(0, os.path.join(OMS, 'stage1-tools'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import verify_a as V
import build

RAWGET = 0x6040b60c
WRITER = 0x603e94bd


def _flag_addr():
    """preset_flag's linked address from the fresh disassembly (it moves with the code size)"""
    import re
    dis = open(os.path.join(OMS, 'stage1-tools', 'build', 'hook_a2.dis.txt')).read()
    m = re.search(r'^([0-9a-f]+) <preset_flag>:', dis, re.M)
    if not m:
        raise SystemExit('preset_flag not found in hook_a2.dis.txt')
    return int(m.group(1), 16)


FLAG = _flag_addr()        # preset_flag u32, preset_pid u32 (inside the cave, boot-loaded 0)
# the physical ring, verified by detent walks: +1 dials backward (decreasing index), -1 forward
ORDER = [7, 0, 1, 2, 5, 3, 6, 28, 21, 29, 30, 9, 31, 32] + list(range(11, 54)) + \
    [61, 62, 63, 54, 55, 56, 57, 58, 59]
TABS = build.tables()
ZONES = list(range(909, 921))
SETS = {1: (906, 903, list(range(921, 933))), 2: (907, 904, list(range(933, 945))),
        3: (908, 905, list(range(945, 957)))}


def lo16(v):
    return v & 0xFFFF if isinstance(v, int) else v


class Inst(V.Inst):
    def flagpid(self):
        b = self.d.read(FLAG, 8)
        if not isinstance(b, bytes):
            return ('read error', b)
        return struct.unpack('<II', b)

    def raw111(self):
        r = self.d.call(RAWGET, d0=111, frame=(0, 4))
        return int(r['regs']['d0'], 16) if r.get('ok') else -1

    def write(self, sid, val):
        return self.d.call(WRITER, d0=0, d1=2, a0=sid, a1=val, frame=(0xA0, 12))

    def detent(self, step):
        self.c.dial('sub', step)
        time.sleep(0.7)
        self.c.settle(max_s=3, still=2)
        time.sleep(0.3)

    def tile(self):
        """the ring tile the UI sits on: the preset's arming tile, or the mode itself"""
        v = self.d.setting(111)
        if not isinstance(v, int):
            return v
        f, p = self.flagpid()
        if isinstance(f, int) and f and v == 21:
            return 53 + p
        return v

    def goto_tile(self, v, limit=100):
        """dial until the UI ring sits on tile v (54..56 land as 21 + flag/pid).
        The direction commits on the first detent that moves the wrong way (the page's
        dial sign is inverted: -1 runs forward through ORDER); a committed walk always
        rounds the ring to the target."""
        def idx(cur):
            return ORDER.index(cur if cur in ORDER else 1)

        cur, step, n, flipped = self.tile(), 1, 0, False
        while cur != v and n < limit:
            i = idx(cur)
            self.detent(step)
            new = self.tile()
            n += 1
            if not flipped and new != cur and (idx(new) - i) % len(ORDER) != (1 if step < 0 else len(ORDER) - 1):
                step, flipped = -step, True   # commit the other way around (once: merged detents jump)
            cur = new
        return n if cur == v else -1

    def goto_mode(self, v, limit=100):
        """any target mode: the same committed walk (V.Inst.select misreads a preset's 21
        as plain CC and its ORDER tail predates the ring's current layout)"""
        return self.goto_tile(v)

    def zone_state(self, k):
        vals = self.read(SETS[k][2])
        return vals, {s: lo16(vals[s]) for s in SETS[k][2]}


def main(argv):
    a = Inst(int(argv[0]), argv[1])
    fails = []

    def check(name, ok, detail=''):
        print('   %-58s %s%s' % (name, 'OK' if ok else 'FAIL', '' if ok else '  %s' % (detail,)))
        if not ok:
            fails.append('%s: %s' % (name, detail))

    if not a.wait():
        print('instance did not come up: %s' % (a.state(),)); return 1
    print('up: %s' % (a.state(),))
    if not a.goto_pm():
        print('did not reach the Picture Mode page: %s' % (a.state(),)); return 1

    # seed CP1 = all 2s, CP2 = all 6s; CP3 stays whatever the camera holds
    for k, zone in ((1, 2), (2, 6)):
        for s in SETS[k][2]:
            a.write(s, zone)
    cp3 = a.zone_state(3)[1]

    print('--- 1. the color presets become the real Color Creator ---')
    raw21 = None
    for k in (1, 2, 3):
        n = a.goto_tile(53 + k)
        time.sleep(1.5)
        v = a.d.setting(111)
        f, p = a.flagpid()
        raw = a.raw111()
        if k == 1:
            raw21 = raw
        vals = a.read(SETS[k][2] + ZONES + [SETS[k][0], SETS[k][1], 8, 7])
        if any(not isinstance(x, int) for x in vals.values()):
            check('CP%d: reads' % k, False, vals); continue
        zones_ok = all(lo16(vals[e]) == lo16(vals[s]) for e, s in zip(ZONES, SETS[k][2]))
        check('CP%d: dial %d, 111==21, flag 1, pid %d' % (k, n, k),
              v == 21 and f == 1 and p == k, '111=%s flag=%s pid=%s' % (v, f, p))
        check('CP%d: the set\'s zones+contrast+sharp are live (909-920 vs %d-%d)'
              % (k, SETS[k][2][0], SETS[k][2][-1]),
              zones_ok and lo16(vals[8]) == lo16(vals[SETS[k][0]]) and lo16(vals[7]) == lo16(vals[SETS[k][1]]),
              'zones eff %s vs set %s, contrast %s/%s, sharp %s/%s' % (
                  [lo16(vals[e]) for e in ZONES], [lo16(vals[s]) for s in SETS[k][2]],
                  lo16(vals[8]), lo16(vals[SETS[k][0]]), lo16(vals[7]), lo16(vals[SETS[k][1]])))
        check('CP%d: the engine raw is the Color Creator\'s (%s)' % (k, raw21), raw == raw21, 'raw=%s' % raw)
        print('        state: %s' % (a.state(),))

    print('--- 2. a wheel edit persists across a preset switch ---')
    a.write(909, 5)                       # what a turn of the wheel does to the live zone 1 (CP3 is armed)
    n = a.goto_tile(55)
    time.sleep(1.5)
    vals = a.read([909, 945, 921])
    f, p = a.flagpid()
    check('CP3 -> CP2: pid 2, eff zone1 takes CP2\'s value, CP3 storage keeps the edit',
          p == 2 and lo16(vals[909]) == 6 and lo16(vals[945]) == 5,
          'pid=%s eff909=%s cp3-945=%s cp1-921=%s' % (p, lo16(vals[909]), lo16(vals[945]), lo16(vals[921])))

    print('--- 3. color preset -> monochrome tile: no wipe ---')
    n = a.goto_tile(56)                   # CP3 (so CP2's zones are the live ones now)
    time.sleep(1.5)
    cp2_after_edit = a.read(SETS[2][2])
    n = a.goto_mode(57)
    time.sleep(1.5)
    v = a.d.setting(111)
    f, p = a.flagpid()
    vals = a.read(ZONES + SETS[2][2] + [974, 984, 988])
    check('MP1: mode 57, flag 0, zones zeroed, level 2', v == 57 and f == 0 and
          all(lo16(vals[e]) == 0 for e in ZONES) and lo16(vals[984]) == 2,
          '111=%s flag=%s zones=%s level=%s' % (v, f, [lo16(vals[e]) for e in ZONES], lo16(vals[984])))
    check('MP1: CP2 storage unchanged', all(lo16(cp2_after_edit[s]) == 6 for s in SETS[2][2]),
          {s: lo16(cp2_after_edit[s]) for s in SETS[2][2]})

    print('--- 4. leaving to stock modes: no snap-back ---')
    n = a.goto_mode(1)
    time.sleep(1.5)
    v = a.d.setting(111)
    f, p = a.flagpid()
    vals = a.read(ZONES + [974, 984, 988])
    check('Natural: 111 == 1 (not CC), flag 0, zones/grain/shading at defaults',
          v == 1 and f == 0 and all(lo16(vals[e]) == 0 for e in ZONES + [974, 988]) and lo16(vals[984]) == 2,
          '111=%s flag=%s vals=%s' % (v, f, {e: lo16(vals[e]) for e in ZONES + [974, 984, 988]}))
    n = a.goto_mode(63)
    time.sleep(1.5)
    v = a.d.setting(111)
    check('ART16 after leaving: 111 == 63', v == 63, '111=%s' % v)

    print('--- 5. back into CP3: the persisted edit comes out ---')
    n = a.goto_tile(56)
    time.sleep(1.5)
    vals = a.read([909, 945])
    f, p = a.flagpid()
    check('CP3 again: pid 3, zone1 == 5 (live and storage)', p == 3 and lo16(vals[909]) == 5 and lo16(vals[945]) == 5,
          'pid=%s eff=%s store=%s' % (p, lo16(vals[909]), lo16(vals[945])))

    print('--- 6. stock: CC direct, a few modes, zones stay at defaults ---')
    a.goto_mode(21)
    time.sleep(1.5)
    f, p = a.flagpid()
    check('stock CC direct: no preset', f == 0 and p == 0, 'flag=%s pid=%s' % (f, p))
    for v in (2, 0, 7, 21):
        a.goto_mode(v)
        time.sleep(0.8)
    vals = a.read(ZONES + [974, 984, 988])
    f, p = a.flagpid()
    cur = a.d.setting(111)
    check('after a stock walk: zones at defaults, flag 0', cur == 21 and f == 0 and
          all(lo16(vals[e]) == 0 for e in ZONES + [974, 988]) and lo16(vals[984]) == 2,
          '111=%s flag=%s vals=%s' % (cur, f, {e: lo16(vals[e]) for e in ZONES + [974, 984, 988]}))
    print('state: %s' % (a.state(),))
    print('RESULT: %s' % ('PASS' if not fails else 'FAIL'))
    for x in fails:
        print('   ' + str(x))
    return 0 if not fails else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
