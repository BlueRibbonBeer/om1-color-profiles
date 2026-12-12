import sys, struct
data = open('E1439999.blk0.bin', 'rb').read()
BASE = 0x60021020
def rt(off): return off + BASE

# 搜 {u32 setting, u32 count, u32 ptr} 三元组,setting 在家族 id 集合里
fam = {897: 'CRT?', 898: 'ART?', 899: 'COLOR_CREATOR', 900: 'CC2(COLOR)', 966: 'MONO', 896: 'family-sel'}
hits = []
for off in range(0, len(data) - 12, 4):
    s, c, p = struct.unpack_from('<III', data, off)
    if s in fam and 1 <= c <= 40 and BASE <= p < BASE + len(data):
        # ptr 指向的表:8B/项?读前几个值
        vals = struct.unpack_from('<4I', data, p - BASE) if p + 16 <= BASE + len(data) else (0, 0, 0, 0)
        hits.append((hex(rt(off)), fam[s], s, c, hex(p), [v for v in vals]))
sys.stdout.write('family-like {setting,count,ptr} triples:\n')
for h in hits:
    sys.stdout.write('  @%s %-13s sid=%d count=%d -> %s vals=%s\n' % h)

# 轮播记录(OM-3 形态):20B {0, value, 0, 0, avail_id};value=54..59 的记录
sys.stdout.write('\n20B carousel records mentioning 54..59 ({0,val,0,0,avail}):\n')
for v in (54, 55, 56, 57, 58, 59):
    pat = struct.pack('<IIIII', 0, v, 0, 0, 0)  # avail 未知,先搜前 16 字节
    pat = pat[:8]
    j = 0
    found = []
    while True:
        j = data.find(pat, j)
        if j < 0: break
        avail = struct.unpack_from('<I', data, j + 16)[0]
        if 1000 <= avail <= 1300:
            found.append((hex(rt(j)), avail))
        j += 4
    sys.stdout.write('  val=%d: %s\n' % (v, found[:6]))
