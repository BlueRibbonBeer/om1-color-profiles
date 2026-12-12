"""stage 3, fix 7 verification: the wheel's gates see the preset CC as its arming tile.

    python -u verify_fix7.py <port> <token>

The mode helper (0x6002d828 -> mode_map) cannot be d.called directly: it ends in a bare
rets, and the debug API's synthetic return faults (the ORIGINAL helper has the same shape,
so that is a harness limit, not a firmware change).  The mapping is proven through what the
gates do with it:
  1. the wheel's zone applier (0x6002d845, frame-return) fed each tile applies exactly that
     set's zones to the live 909-920 -- the path a sector turn takes inside the preset;
  2. the preset bookkeeping itself: in CPk the flag reads k and the live zones equal the
     set's (fix6 behaviour, unchanged by the helper patch);
  3. outside presets the flag is down, so mode_map returns plain modes by construction
     (disassembly-checked; the GUI gates do not run in the emulator);
  4. the full fix6 regression suite end to end.
"""
import sys
import time

sys.path.insert(0, '../stage0-tools')
sys.path.insert(0, '../stage1-tools')
sys.path.insert(0, '.')
import verify_fix6 as F

APPLY = 0x6002d845


def lo16(v):
    return v & 0xFFFF if isinstance(v, int) else v


def main(argv):
    port, tok = int(argv[0]), argv[1]
    a = F.Inst(port, tok)
    d = a.d
    fails = []

    def check(name, ok, detail=''):
        print('   %-64s %s%s' % (name, 'OK' if ok else 'FAIL', '' if ok else '  %s' % (detail,)), flush=True)
        if not ok:
            fails.append('%s: %s' % (name, detail))

    if not a.wait():
        print('not up', flush=True); return 1
    if not a.goto_pm():
        print('no PM page: %s' % (a.state(),)); return 1

    for k, zone in ((1, 2), (2, 6), (3, 7)):
        for s in F.SETS[k][2]:
            a.write(s, zone)
    print('seeded CP1=2 CP2=6 CP3=7', flush=True)

    print('--- 1. the wheel\'s zone applier, fed each tile (the gates\' mapped value) ---', flush=True)
    for tile, k, zone in ((54, 1, 2), (55, 2, 6), (56, 3, 7)):
        r = d.call(APPLY, d0=tile, limit=100000, frame=(0, 4))
        ok = r.get('ok')
        zones = [lo16(x) for x in a.read(list(range(909, 921))).values()]
        check('applier(tile %d): CP%d set lands live in 909-920' % (tile, k),
              ok and all(z == zone for z in zones), 'zones=%s r=%s' % (zones, r.get('error', 'ok')))

    print('--- 2. the preset bookkeeping (fix6 behaviour unchanged) ---', flush=True)
    n = a.goto_tile(54); time.sleep(1.5)
    v, (f, p) = d.setting(111), a.flagpid()
    zones = [lo16(x) for x in a.read(list(range(909, 921))).values()]
    check('CP1 preset: 111==21 flag 1 pid 1, zones == set', v == 21 and f == 1 and p == 1 and all(z == 2 for z in zones),
          '111=%s flag=%s pid=%s zones=%s' % (v, f, p, zones))
    a.goto_tile(56); time.sleep(1.5)
    v, (f, p) = d.setting(111), a.flagpid()
    check('CP3 preset: pid 3 (the mapping input)', v == 21 and f == 1 and p == 3, '111=%s flag=%s pid=%s' % (v, f, p))
    a.goto_mode(57); time.sleep(1.5)
    v, (f, p) = d.setting(111), a.flagpid()
    check('leaving to MP1: flag down (mode_map passes 57 through by construction)', v == 57 and f == 0,
          '111=%s flag=%s' % (v, f))

    print('--- 3. the fix6 regression suite ---', flush=True)
    rc = F.main([str(port), tok])
    check('verify_fix6 end to end', rc == 0, 'rc=%s' % rc)
    print('RESULT: %s' % ('PASS' if not fails else 'FAIL'), flush=True)
    for x in fails:
        print('   ' + str(x))
    return 0 if not fails else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
