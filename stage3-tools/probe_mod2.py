import sys, time, json
sys.path.insert(0, '../stage0-tools'); sys.path.insert(0, '../stage1-tools')
import omdbg, verify_a as V
port, tok = int(sys.argv[1]), sys.argv[2]
d = omdbg.Dbg(port, tok, 'e146'); a = V.Inst(port, tok)
a.goto_pm()
pr = d.probe(pcs=[0x60ba9c4f, 0x6030f0ed, 0x6040b65f])
print('probe:', json.dumps(pr)[:300])
a.c.dial('sub', 1); time.sleep(1.0); a.c.settle(max_s=3, still=2); time.sleep(0.5)
h = d.hits(200)
print('keys:', list(h.keys()))
for x in h.get('hits', [])[:6]:
    print(json.dumps(x)[:300])
d.call(0x603e94bd, d0=0, d1=2, a0=616, a1=1, frame=(0xA0, 12)); time.sleep(0.3)
h = d.hits(200)
for x in h.get('hits', [])[:6]:
    print('W', json.dumps(x)[:300])
print('111 =', d.setting(111))
