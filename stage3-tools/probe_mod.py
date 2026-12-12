"""which setting-write paths run in the emulator: the modified handler (0x60ba9c4f), the cave hook, the writer, the raw property write"""
import sys, time
sys.path.insert(0, '../stage0-tools'); sys.path.insert(0, '../stage1-tools')
import omdbg, verify_a as V
port, tok = int(sys.argv[1]), sys.argv[2]
d = omdbg.Dbg(port, tok, 'e146'); a = V.Inst(port, tok)
P = {'mod': 0x60ba9c4f, 'cave': 0x6030f0ed, 'writer': 0x603e94bd, 'raww': 0x6040b65f, 'sync': 0x6030f142, 'stub17c': 0x60ae017c, 'setter75f1': 0x603e75f1}
names = {v: k for k, v in P.items()}
def hits(tag):
    h = d.hits(200).get('hits', [])
    seq = []
    for x in h:
        pc = int(x['pc'], 16) if isinstance(x['pc'], str) else x['pc']
        rg = x.get('regs', {})
        sid = rg.get('d0') if names.get(pc) != 'raww' else rg.get('d0')
        seq.append('%s(d0=%s,a0=%s)' % (names.get(pc, hex(pc)), sid, rg.get('a0')))
    print('[%s] %d hits: %s' % (tag, len(h), ' | '.join(seq[:16])), flush=True)
d.probe(pcs=list(P.values()))
a.goto_pm()
print('mode', d.setting(111))
a.c.dial('sub', 1); time.sleep(1.0); a.c.settle(max_s=3, still=2); time.sleep(0.5)
print('mode after dial', d.setting(111)); hits('dial')
d.call(0x603e94bd, d0=0, d1=2, a0=616, a1=1, frame=(0xA0, 12)); time.sleep(0.3)
hits('writer d1=2 on 616')
d.call(0x603e94bd, d0=0, d1=1, a0=616, a1=-1, frame=(0xA0, 12)); time.sleep(0.3)
print('616 now', d.setting(616)); hits('writer d1=1 on 616')
d.call(0x603e75f1, d0=616, d1=0, a0=1, a1=-2, frame=(0xA0, 20), limit=200000); time.sleep(0.3)
print('616 now', d.setting(616)); hits('setter 0x603e75f1 on 616')
