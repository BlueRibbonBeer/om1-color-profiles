"""stage 3, CC2 verification in the emulator (the application side; the engine is not emulated).

    python -u -I verify_cc2.py <port> <token> <a|b>
      a = the request block alone, b = and the engine moved to node 11

1. the patches are live: the jumps, the cave code and the section end word read back as built;
2. cc2_fill: a request block gets type code 9 at +247 and settings 909..920 clamped to -5..+5 at +252..+263,
   nothing else touched;
3. the property API still behaves: the getter gives what its core gives, with and without an object, for
   other properties; the setter still writes;
4. cc2_sync, the editor side: nothing before the Color Creator was left and entered again; then the cursor
   picks the zone and the vivid dial sets it;
5. (b) the engine side: the node the application writes as 9 is stored as 11 once armed, the application
   reads 9 back, the zones and the set went out as the OM-3 writes them, and another node releases it;
6. the real path: the mode dial runs the handler hook and the node chain; entering the Color Creator the
   second time holds the engine on 11, leaving releases it;
7. regression: the mode ring is walked with the same detent counts as the base (1 -> 21 -> 63 -> 9 -> 1).
"""
import re
import struct
import sys
import time

sys.path.insert(0, '../stage0-tools')
sys.path.insert(0, '../stage1-tools')
import omdbg
import verify_a as V

WRITER, READER, GETTER = 0x603e94bd, 0x603e94a4, 0x603e63fb
HANDLER = 0x60ba9c4f            # the settings-being-modified handler: (setting, value, context, flag)
ACC, CACHED = 0x60463765, 0x60463822   # the node's handle accessor, and the cached reader {node, 17601} that packs records
HND, HND2 = 0xa32e8d30, 0xa32e8d58     # their two handles (bound here by hand: the module that binds them does not run in the emulator)
PGET, PSET, PFIND, PREAD = 0x60063401, 0x600634b2, 0x60062554, 0x60063aa1
SITES = {   # address: (section, the stock bytes, variants)
    0x60540c39: ('hookP', 'f042a00bc91d', 'ab'),
    0x60ba9c4f: ('hookM', '470c8793f1e2', 'ab'),
    0x6006356f: ('hookS', '9786831e92', 'b'),
    0x60063401: ('hookG', '8782b000c912', 'b'),
    0x60463765: ('hookA', 'fca0308d2ea3', 'b'),
}
BUF = 0xa32e9800
FAM = BUF + 0x300                 # a stand-in for the creative object's family byte (object + 37689)
PACK_NEXT, PACK_COPY = 0x60540c5a, 0x60540c3f     # the packer after the hook: the family-12 test, the stock zone copy
ZONE = [h * 12 // 30 for h in range(30)]


def hitreg(x, k):
    """a register of a probe hit, as a number"""
    v = (x.get('regs') or {}).get(k)
    return int(v, 16) if isinstance(v, str) else v


def s32(v):
    v &= 0xFFFFFFFF
    return v - (1 << 32) if v >= 0x80000000 else v


def s16(v):
    v &= 0xFFFF
    return v - 65536 if v > 32767 else v


def labels(variant):
    """the cave's label addresses from the linked listing of this variant"""
    lab = {}
    for m in re.finditer(r'^([0-9a-f]{8}) <([^>]+)>:\s*$', open('cc2/build-%s/cc2.dis.txt' % variant).read(), re.M):
        lab.setdefault(m.group(2), int(m.group(1), 16))
    return lab


def main(argv):
    port, tok, variant = int(argv[0]), argv[1], (argv[2] if len(argv) > 2 else 'b')
    node = variant == 'b'
    d = omdbg.Dbg(port, tok, 'e146')
    c = d.c
    L = labels(variant)
    CAVE_PACK, CC2_FILL, CAVE_MOD, CC2_SYNC, CC2_PUSH = L['cave_pack'], L['cc2_fill'], L['cave_mod'], L['cc2_sync'], L['cc2_push']
    CAVE_SET, CAVE_GET = L.get('cave_set'), L.get('cave_get')
    GUARD, SEEN, ARMED, N11 = L['cm_guard'], L['cm_flags'], L['cm_armed'], L['cm_node11']   # cm_seen sits on cm_flags (the listing keeps one name per address)
    fails = []

    def check(name, ok, detail=''):
        print('   %-78s %s%s' % (name, 'OK' if ok else 'FAIL', '' if ok else '  %s' % (detail,)), flush=True)
        if not ok:
            fails.append('%s: %s' % (name, detail))

    def wait():
        t0 = time.time()
        while time.time() - t0 < 240:
            try:
                if c.status().get('phase') == 'running':
                    return True
            except Exception:
                pass
            time.sleep(4)
        return False

    if not wait():
        print('not up')
        return 1

    def w(sid, val):
        return d.call(WRITER, d0=0, d1=2, a0=sid, a1=val, frame=(0xA0, 12))

    def r(sid):
        return s16(d.setting(sid))

    def pget(i, part=0, obj=0):
        res = d.call(PGET, d0=i, d1=part, a0=obj, limit=100000, frame=(0, 12))
        return s32(int(res['regs']['d0'], 16) if isinstance(res['regs']['d0'], str) else res['regs']['d0'])

    def pobj(i):
        res = d.call(PFIND, d0=i, limit=50000, frame=(0, 20))
        a0 = int(res['regs']['a0'], 16) if isinstance(res['regs']['a0'], str) else res['regs']['a0']
        return a0, (d.u32s(a0 + 4, 1)[0] if a0 else 0)

    def pcore(i, part, obj):
        """the getter's core itself: what is stored, not what the getter hook shows the application"""
        res = d.call(PREAD, d0=i, d1=part, a0=obj, limit=50000, frame=(0, 12))
        return s32(int(res['regs']['d0'], 16) if isinstance(res['regs']['d0'], str) else res['regs']['d0'])

    def pread(i, part=0):
        """the stored value, straight from the object (bypasses the getter hook)"""
        return pcore(i, part, pobj(i)[1])

    def pset(i, part, v):
        return d.call(PSET, d0=i, d1=part, a0=0, a1=v, limit=300000, frame=(0xF0, 40))

    def flag(a):
        return struct.unpack('<I', d.read(a, 4))[0]

    def setflag(a, v):
        """a 32-bit word as the machine keeps it: the write op takes the bytes in memory order"""
        return d.write(a, struct.pack('<I', v & 0xFFFFFFFF).hex())

    def sync(sid, val):
        return d.call(CC2_SYNC, d0=sid, d1=val, limit=600000, frame=(0, 4))

    def flags():
        return {'seen': flag(SEEN), 'armed': flag(ARMED), 'node11': flag(N11), 'guard': flag(GUARD)}

    def drain():
        """the probe's hit list keeps what it caught before; empty it so that the next read is this step's"""
        d.hits(20000)

    print('--- 1. the patches are live (variant %s) ---' % variant, flush=True)
    for addr, (sec, stock, vs) in sorted(SITES.items()):
        if variant not in vs:
            continue
        blob = open('cc2/build-%s/%s.bin' % (variant, sec), 'rb').read()
        got = d.read(addr, len(blob))
        target = (addr + struct.unpack_from('<i', blob, 1)[0]) & 0xFFFFFFFF
        check('%s at 0x%08x (stock %s) -> 0x%08x' % (sec, addr, stock, target), got == blob, got.hex() if isinstance(got, bytes) else got)
    text = open('cc2/build-%s/text.bin' % variant, 'rb').read()
    code_len = GUARD - 0x6030f05c              # the code and the read-only data; the four flag words follow (checked below)
    cave = d.read(0x6030f05c, code_len)
    check('cave code 0x6030f05c (%d B of %d, the rest being the flags)' % (code_len, len(text) - 1), cave == text[1:1 + code_len], cave.hex()[:40] if isinstance(cave, bytes) else cave)
    check('cave tail still free (%d B of 0xFF)' % (1349 - len(text)), d.read(0x6030f05b + len(text), 1349 - len(text)) == b'\xff' * (1349 - len(text)))
    ew = d.read(0x60045f05, 4)
    check('section end word 1 = 0x60349990', struct.unpack('<I', ew)[0] == 0x60349990, ew)
    check('flags start at 0 (%s)' % flags(), not any(flags().values()), flags())

    print('--- 2. cc2_fill: the request block ---', flush=True)
    zones = [0, 1, 2, 3, 4, 5, -1, -2, -3, -4, -5, 7]
    for i, z in enumerate(zones):
        w(909 + i, z)
    check('settings 909..920 hold what was written (7 stays, to be clamped)', [r(909 + i) for i in range(12)] == zones)
    d.write(BUF, 'aa' * 512)
    d.call(CC2_FILL, a0=BUF, frame=(0, 4), limit=200000)
    blk = d.read(BUF, 512)
    if isinstance(blk, bytes):
        b = [x - 256 if x > 127 else x for x in blk[252:264]]
        rest = all(x == 0xAA for i, x in enumerate(blk) if i != 247 and not 252 <= i < 264)
        check('request +247 = 9 (Color Creator 2, set 1)', blk[247] == 9, blk[247])
        check('request +252..+263 = the zones clamped to -5..+5', b == [0, 1, 2, 3, 4, 5, -1, -2, -3, -4, -5, 5], b)
        check('nothing else in the block touched', rest)
    else:
        check('cc2_fill ran', False, str(blk)[:200])

    print('--- 2b. the packer hook itself, entered as the packer reaches it ---', flush=True)
    a = V.Inst(port, tok)
    if not a.goto_pm():
        check('picture mode page reached', False, a.state())
    if a.select(21) < 0:
        check('the Color Creator tile reached by the dial', False, d.setting(111))
    sp_top = hitreg(d.call(CC2_FILL, a0=BUF, frame=(0, 4), limit=200000), 'sp')       # the harness stack's top: where calls start
    S = 8                                                                               # with a frame of 8 the call's first stack word sits at the entry's (12,sp)
    marks = []

    def pack(fam):
        """cave_pack with a2 on a family byte and the packer's request at (12,sp); ends where the hook hands back"""
        d.write(BUF, 'aa' * 512)
        d.write(FAM, '%02x' % fam)
        res = d.dbg({'op': 'call', 'fn': hex(CAVE_PACK), 'regs': {'a2': FAM}, 'frame': [0, S], 'stack': [BUF], 'stops': [hex(PACK_NEXT), hex(PACK_COPY)],
                     'read': [[BUF + 244, 28]], 'limit': 200000})
        return res

    def run(fam, held, zones, label):
        if node:
            setflag(N11, 1 if held else 0)
        if isinstance(zones, list):
            for i, z in enumerate(zones):
                w(909 + i, z)
        res = pack(fam)
        ok = res.get('ok')
        if not ok:
            check(label, False, str(res)[:300])
            return
        r = res.get('result', res)
        blk = bytes.fromhex(r['reads'][0]['hex']) if r.get('reads') else b''
        regs = {k: hitreg(r, k) for k in ('d2', 'd3', 'a2', 'a3', 'sp')}
        stop = r.get('stop', {}).get('runtime') if isinstance(r.get('stop'), dict) else None
        stop = int(stop, 16) if isinstance(stop, str) else stop
        if not marks:
            marks.append(regs)
        good = r.get('end') == 'stop' and regs == marks[0]
        want_copy = fam == 11
        good = good and stop == (PACK_COPY if want_copy else PACK_NEXT)
        b = [x - 256 if x > 127 else x for x in blk[8:20]]             # +252..+263
        if want_copy or not held or fam != 9:
            good = good and blk == b'\xaa' * 28
        else:
            good = good and blk[3] == 9 and b == [max(-5, min(5, z)) for z in zones] and all(x == 0xAA for i, x in enumerate(blk) if i != 3 and not 8 <= i < 20)
        check(label, good, '%s end=%s stop=%s regs=%s block=%s' % (ok, r.get('end'), r.get('stop'), regs, blk.hex()))

    run(9, True, [0, 1, 2, 3, 4, 5, -1, -2, -3, -4, -5, 7], 'family 9 while held: type code 9 and the zones, then the stock family-12 test')
    if node:
        run(9, False, None, 'family 9, not held: nothing written, the stock path')
    run(11, False, None, 'a native family 11: the stock zone copy')
    run(7, True, None, 'another family while held: nothing written, the stock path')
    run(12, True, None, 'a native family 12 while held: nothing written, the stock path')
    if node:
        setflag(N11, 0)

    print('--- 3. the property API still behaves ---', flush=True)
    ok = True
    for i, part in ((63210, 0), (63210, 11), (63153, 0), (17601, 0), (38017, 0), (35825, 2), (33449, 0), (40401, 3)):
        obj = pobj(i)[1]
        a, b = pget(i, part, obj), pcore(i, part, obj)
        good = a == b and d.call(PGET, d0=i, d1=part, a0=0, frame=(0, 12)).get('ok') is True
        if not good:
            ok = False
            print('      %d[%d]: getter %s, core %s' % (i, part, a, b))
    check('the getter gives its core\'s value for other properties and parts', ok)
    check('the getter with an object (the application\'s handle path)', pget(38017, 0, pobj(38017)[1]) == pcore(38017, 0, pobj(38017)[1]))
    check('the getter of a property that does not exist gives 0 (no fault)', pget(63857, 0) == 0)
    old10 = [pread(63210, k) for k in range(13)]
    pset(63210, 3, 4)
    check('the setter still writes (63210[3] := 4)', pread(63210, 3) == 4, pread(63210, 3))
    for k in range(13):
        if pread(63210, k) != old10[k]:
            pset(63210, k, old10[k])
    check('  and restores', [pread(63210, k) for k in range(13)] == old10)

    print('--- 4. cc2_sync: the editor side ---', flush=True)
    a = V.Inst(port, tok)                        # group 3 spent the name on a value
    if not a.goto_pm():
        check('picture mode page reached', False, a.state())
    a.select(21)
    for i in range(12):
        w(909 + i, 0)
    w(615, 0); w(616, 0)
    setflag(SEEN, 0); setflag(ARMED, 0); setflag(N11, 0); setflag(GUARD, 0)
    if node:
        sync(616, 3)
        check('before the Color Creator was left and re-entered a vivid write changes nothing', r(909) == 0 and flags()['armed'] == 0, '909=%d %s' % (r(909), flags()))
        sync(111, 21)
        check('entering the Color Creator right after power-up stays stock (not armed)', flags()['armed'] == 0, flags())
        sync(111, 9)
        check('another picture mode: seen, not armed', flags() == {'seen': 1, 'armed': 0, 'node11': 0, 'guard': 0}, flags())
        old_set, old_zones = pread(63153, 0), [pread(63210, k) for k in range(12)]
        for i, z in enumerate((0, 1, 2, 3, 4, 5, -1, -2, -3, -4, -5, 7)):
            w(909 + i, z)
        sync(111, 21)
        check('entering again arms it', flags()['armed'] == 1, flags())
        check('  the engine was on node 9: the zones and the set go out first', pread(63153, 0) == 1 and [pread(63210, k) for k in range(12)] == [0, 1, 2, 3, 4, 5, -1, -2, -3, -4, -5, 5], '%s %s' % (pread(63153, 0), [pread(63210, k) for k in range(12)]))
        check('  the engine is stored on node 11', pread(38017, 0) == 11, pread(38017, 0))
        check('  the application reads the node as 9 (with and without the object)', pget(38017, 0) == 9 and pget(38017, 0, pobj(38017)[1]) == 9, '%s %s' % (pget(38017, 0), pget(38017, 0, pobj(38017)[1])))
        check('  node11 flag 1, guard back to 0', flags()['node11'] == 1 and flags()['guard'] == 0, flags())
    else:
        sync(111, 21)
    for i in range(12):
        w(909 + i, 0)
    w(615, 0); w(616, 0)
    w(911, 3); w(616, 0)
    sync(615, 7)                       # the cursor: hue 7 -> zone 2
    check('cursor moved (hue 7 -> zone 2): the vivid dial shows zone 2 (= 3)', r(616) == 3, r(616))
    w(615, 3); w(616, 0)               # zone 1
    sync(616, -2)
    check('vivid dial (hue 3 -> zone 1): zone 1 := -2', r(910) == -2, r(910))
    check('  and zone 2 keeps 3', r(911) == 3, r(911))
    if node:
        check('  and property 63210[1] follows (-2)', pread(63210, 1) == -2, pread(63210, 1))
    sync(616, 9)
    check('out of range: the zone is clamped to +5', r(910) == 5, r(910))
    sync(616, -9)
    check('out of range: the zone is clamped to -5', r(910) == -5, r(910))
    w(911, 9); w(616, 0)
    sync(615, 7)
    check('zone 2 holds 9: the dial is clamped to +4', r(616) == 4, r(616))
    w(615, 25); w(919, -3)             # zone 10
    sync(615, 25)
    check('hue 25 -> zone 10: the dial shows -3', r(616) == -3, r(616))
    check('hue 29 -> zone 11, the table is hue*12/30', ZONE[:8] == [0, 0, 0, 1, 1, 2, 2, 2] and ZONE[-1] == 11)
    sync(700, 5)
    check('another setting through the sync: nothing happens (no fault)', flags()['guard'] == 0)
    if node:
        sync(111, 1)
        check('leaving the Color Creator: not armed, the engine still held until the application writes a node', flags()['armed'] == 0 and flags()['node11'] == 1 and pread(38017, 0) == 11, flags())
        sync(616, 4)
        check('  a vivid write outside the Color Creator changes nothing', r(910) == -5, r(910))
        pset(38017, 0, 2)
        check('the application writes node 2: released, read back as 2', pread(38017, 0) == 2 and pget(38017, 0) == 2 and flags()['node11'] == 0, '%s %s %s' % (pread(38017, 0), pget(38017, 0), flags()))
        pset(38017, 0, 9)
        check('not armed: a node-9 write stays 9 (stock)', pread(38017, 0) == 9 and flags()['node11'] == 0, '%s %s' % (pread(38017, 0), flags()))
        # the real path's shape: armed by the stock handler while the engine is elsewhere, then the application's
        # own write of node 9 arrives at the setter's core
        pset(38017, 0, 2)
        sync(111, 21)
        check('armed with the engine elsewhere: the sync itself moves nothing', flags()['armed'] == 1 and flags()['node11'] == 0 and pread(38017, 0) == 2, '%s %s' % (pread(38017, 0), flags()))
        w(919, 0); w(910, -1); w(911, 3); w(912, 5); w(913, -5); w(914, 9)
        pset(38017, 0, 9)
        check('the application writes node 9: stored as 11, read back as 9, held', pread(38017, 0) == 11 and pget(38017, 0) == 9 and flags()['node11'] == 1 and flags()['guard'] == 0, '%s %s %s' % (pread(38017, 0), pget(38017, 0), flags()))
        check('  the set and the zones went out with it (the 9 clamped to 5)', pread(63153, 0) == 1 and [pread(63210, k) for k in range(12)] == [0, -1, 3, 5, -5, 5, 0, 0, 0, 0, 0, 0], '%s %s' % (pread(63153, 0), [pread(63210, k) for k in range(12)]))
        check('  the picture mode still reads 21 to the application while held', d.setting(111) == 21 and d.call(GETTER, d0=111, frame=(0, 4)).get('ok') is True, d.setting(111))
        pset(38017, 0, 9)
        check('a second node-9 write (the mode applied again): still 11', pread(38017, 0) == 11 and flags()['node11'] == 1, '%s %s' % (pread(38017, 0), flags()))
        w(912, 2)
        pset(38017, 0, 9)
        check('  and the set and the zones go out again with it (an engine reset since would have lost them)', pread(63210, 3) == 2 and pread(63153, 0) == 1 and pread(38017, 0) == 11, '%s %s' % (pread(63210, 3), pread(63153, 0)))
        pset(63153, 0, 7)                       # a sentinel only the push itself would overwrite
        setflag(GUARD, 1)
        pset(38017, 0, 9)
        setflag(GUARD, 0)
        check('a node-9 write from inside the editor code (guard set): only the hold is kept, nothing re-sent', pread(38017, 0) == 11 and flags()['node11'] == 1 and pread(63153, 0) == 7, '%s %s %s' % (pread(38017, 0), flags(), pread(63153, 0)))
        w(915, 6)
        check('  (the base itself carries settings 909..920 into property 63210: a plain settings write)', pread(63210, 6) == 6, pread(63210, 6))
        pset(38017, 0, 11)
        check('a node-11 write stays 11 and does not release', pread(38017, 0) == 11 and pget(38017, 0) == 9 and flags()['node11'] == 1, '%s %s %s' % (pread(38017, 0), pget(38017, 0), flags()))
        pset(38017, 0, 10)
        check('another node releases it (read back as stored)', pread(38017, 0) == 10 and pget(38017, 0) == 10 and flags()['node11'] == 0, '%s %s' % (pread(38017, 0), flags()))
        pset(38017, 0, 9)
        check('still armed: the next node-9 write is held again', pread(38017, 0) == 11 and flags()['node11'] == 1, '%s %s' % (pread(38017, 0), flags()))
        pset(38017, 3, 7)
        check('a write to another part of the node property is not touched', pread(38017, 3) == 7 and pread(38017, 0) == 11 and flags()['node11'] == 1, '%s' % (flags(),))
        pset(38017, 0, 2)
        check('released', pread(38017, 0) == 2 and pget(38017, 0) == 2 and flags()['node11'] == 0, '%s' % (flags(),))
        setflag(ARMED, 0); setflag(SEEN, 0)
        pset(38017, 0, 9)
        check('not armed, back on the stock node of the mode the application is in', pread(38017, 0) == 9 and flags() == {'seen': 0, 'armed': 0, 'node11': 0, 'guard': 0} and d.setting(111) == 21, '%s %s %s' % (pread(38017, 0), flags(), d.setting(111)))
        # restore the properties the first entry sent out
        pset(63153, 0, old_set)
        for k in range(12):
            if pread(63210, k) != old_zones[k]:
                pset(63210, k, old_zones[k])
        setflag(SEEN, 0); setflag(ARMED, 0); setflag(N11, 0)

    print('--- 5. the real path: the mode dial, the stock handler, the node chain ---', flush=True)
    for i in range(12):
        w(909 + i, 0)
    w(615, 0); w(616, 0)
    if a.select(1) < 0:
        check('mode 1 selected', False, d.setting(111))
    if node:
        setflag(SEEN, 0); setflag(ARMED, 0); setflag(N11, 0)     # as after power-up: getting here left the Color Creator
    d.probe(pcs=[CAVE_MOD, CAVE_SET] if node else [CAVE_MOD])
    drain()
    a.select(21)                           # the dial walks 1 -> 2 -> 5 -> 3 -> 6 -> 28 -> 21
    time.sleep(0.5)
    h = d.hits(20000).get('hits', [])
    mods = [(hitreg(x, 'd0'), hitreg(x, 'd1')) for x in h if hitreg(x, 'pc') == CAVE_MOD]
    check('each detent runs the handler hook with d1 = the mode being written', mods == [(111, 2), (111, 5), (111, 3), (111, 6), (111, 28), (111, 21)], mods)
    ctx = next((hitreg(x, 'a0') for x in h if hitreg(x, 'pc') == CAVE_MOD), 0)

    def real(sid, val):
        """the stock handler as the Color Creator's dials reach it: (setting, value, context, flag), its caller's frame"""
        return d.call(HANDLER, d0=sid, d1=val, a0=ctx, a1=0, frame=(0xF0, 68), limit=4000000)

    if node:
        check('first Color Creator entry after power-up (by the dial): stock, engine on node 9', pread(38017, 0) == 9 and flags() == {'seen': 0, 'armed': 0, 'node11': 0, 'guard': 0}, '%s %s' % (pread(38017, 0), flags()))
        a.select(1)                       # 21 -> 28 -> 6 -> 3 -> 5 -> 2 -> 1
        time.sleep(0.5)
        check('left once: seen, not armed', flags() == {'seen': 1, 'armed': 0, 'node11': 0, 'guard': 0}, flags())
        d.probe(pcs=[CAVE_MOD, CAVE_SET])
        drain()
        a.select(21)
        time.sleep(1.0)
        check('entered again by the dial: armed and the engine held on node 11', flags()['armed'] == 1 and flags()['node11'] == 1 and pread(38017, 0) == 11, '%s %s' % (pread(38017, 0), flags()))
        check('  the application reads node 9 (the getter hook)', pget(38017, 0) == 9 and pget(38017, 0, pobj(38017)[1]) == 9, '%s' % (pget(38017, 0),))
        check('  set 1 and the zones went out', pread(63153, 0) == 1 and all(pread(63210, k) == 0 for k in range(12)), '%s %s' % (pread(63153, 0), [pread(63210, k) for k in range(12)]))
        h = d.hits(20000).get('hits', [])
        pcs = {hitreg(x, 'pc') for x in h}
        nodes = [(hitreg(x, 'd0'), hitreg(x, 'd1'), hitreg(x, 'a1')) for x in h if hitreg(x, 'pc') == CAVE_SET and hitreg(x, 'd0') == 38017]
        check('  the handler hook and the setter hook both ran', CAVE_MOD in pcs and CAVE_SET in pcs, [hex(p) for p in sorted(pcs)][:8])
        check("  the walk's node writes reached the setter hook: 3, 4, 5, 6, 10, then the 9 that became 11", nodes == [(38017, 0, 3), (38017, 0, 4), (38017, 0, 5), (38017, 0, 6), (38017, 0, 10), (38017, 0, 9)], nodes)
        setflag(HND, pobj(38017)[1])
        setflag(HND2, pobj(17601)[1])
        res = d.call(ACC, frame=(0, 0), limit=5000)
        v = s32(hitreg(res, 'd0')) if res.get('ok') else None
        check('the handle accessor (what the cached reader packs into records) hands out 9 while held', res.get('ok') and v == 9, '%s %s' % (res.get('ok'), v))
        d.write(BUF, 'aa' * 16)
        res = d.call(CACHED, a0=BUF, frame=(0x20, 8), limit=50000)      # called as `call f,[a2],8` (a2 = 0x20)
        pair = d.read(BUF, 2)
        check('  and so does the cached reader {node, 17601}', res.get('ok') and pair[0] == 9, '%s %s' % (res.get('ok'), pair.hex() if isinstance(pair, bytes) else pair))
        setflag(HND, 0)
        setflag(HND2, 0)
        w(615, 0); w(616, 0); w(910, -1); w(911, 3)
        res = real(615, 7)
        check("the stock handler, cursor onto zone 2 (hue 7): the vivid value is zone 2's (3)", res.get('ok') and r(615) == 7 and r(616) == 3 and flags()['guard'] == 0, '%s 615=%s 616=%s %s' % (res.get('ok'), r(615), r(616), flags()))
        res = real(616, -2)
        check('the stock handler, vivid dial -2 on zone 2: zone 2 := -2, property 63210[2] follows', res.get('ok') and r(911) == -2 and r(616) == -2 and pread(63210, 2) == -2 and r(910) == -1, '%s 910=%s 911=%s 616=%s %s' % (res.get('ok'), r(910), r(911), r(616), pread(63210, 2)))
        res = real(615, 3)
        check("the stock handler, cursor onto zone 1: the vivid value is zone 1's (-1)", res.get('ok') and r(615) == 3 and r(616) == -1 and r(911) == -2, '%s 615=%s 616=%s 911=%s' % (res.get('ok'), r(615), r(616), r(911)))
        check('  the engine still held, the guard back to 0', flags()['node11'] == 1 and pread(38017, 0) == 11 and flags()['guard'] == 0, '%s %s' % (pread(38017, 0), flags()))
        a.select(1)
        time.sleep(1.0)
        check("leaving by the dial: released, the engine on mode 1's node", flags()['armed'] == 0 and flags()['node11'] == 0 and pread(38017, 0) == pget(38017, 0) == 2, '%s %s' % (pread(38017, 0), flags()))
        res = real(616, 4)
        check('a vivid write outside the Color Creator changes no zone (616 itself is written, as stock)', res.get('ok') and r(911) == -2 and r(616) == 4, '%s 911=%s 616=%s' % (res.get('ok'), r(911), r(616)))
        w(616, 0)
        setflag(HND, pobj(38017)[1])
        res = d.call(ACC, frame=(0, 0), limit=5000)
        v = s32(hitreg(res, 'd0')) if res.get('ok') else None
        check('released: the accessor hands out the stored node again (2)', res.get('ok') and v == 2, '%s %s' % (res.get('ok'), v))
        setflag(HND, 0)
        setflag(SEEN, 0)
    else:
        check('variant a leaves the node alone: node 9 stored', pread(38017, 0) == 9, pread(38017, 0))
        for i in range(12):
            w(909 + i, 0)
        w(615, 0); w(616, 0)
        real(615, 7)
        res = real(616, 3)
        check('variant a, the stock handler on the Color Creator: the vivid dial edits the zone under the cursor (settings; the base binding carries it to 63210)', res.get('ok') and r(615) == 7 and r(911) == 3 and r(616) == 3 and pread(63210, 2) == 3, '%s 615=%s 911=%s 616=%s %s' % (res.get('ok'), r(615), r(911), r(616), pread(63210, 2)))
        a.select(1)

    print('--- 6. regression: the mode ring as on the base ---', flush=True)
    cur = d.setting(111)
    if cur != 1:
        a.select(1)
    exp = {21: 6, 63: 9, 9: 12, 1: 9}     # base: from 1 (the trace of 2026-12-07)
    for t, n_exp in exp.items():
        n = a.select(t)
        check('dial -> %s in %s detents (base %d)' % (t, n, n_exp), n == n_exp, 'now %s' % d.setting(111))
        time.sleep(0.5)
    st = d.state()
    check('still running, no error', st.get('phase') == 'running' and not st.get('error'), st)
    print('state: %s' % (st,), flush=True)
    print('RESULT: %s (%d failed)' % ('PASS' if not fails else 'FAIL', len(fails)), flush=True)
    for f in fails:
        print('   - %s' % f)
    return 0 if not fails else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
