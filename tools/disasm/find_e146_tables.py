import sys, struct
data = open('E1439999.blk0.bin', 'rb').read()
BASE = 0x60021020
def rt(off): return off + BASE
def at(addr): return addr - BASE

# 1) 正确读 values 数组(40 × u32)
VAL = 0x605e7010
vals = struct.unpack_from('<40I', data, at(VAL))
sys.stdout.write('values u32[40] @0x605e7010:\n' + str([v for v in vals]) + '\n')
sys.stdout.write('last == 63 sentinel: %s\n\n' % (vals[-1] == 63))

# 2) 504/505 描述符记录
DB = 0x605fe3fc
found = {}
for i in range(1607):
    o = at(DB) + 20 * i
    rid = struct.unpack_from('<H', data, o)[0]
    if rid in (111, 504, 505):
        allowed, valuesp = struct.unpack_from('<II', data, o + 4)
        nbytes, esz = struct.unpack_from('<HH', data, o + 12)
        found[rid] = (i, allowed, valuesp, nbytes, esz)
        sys.stdout.write('desc %d: rec#%d allowed(records)@%s values@%s size=%d stride=%d\n' % (rid, i, hex(allowed), hex(valuesp), nbytes, esz))

# 3) E148 的关键断言在 E146 是否成立:labels 表 41.. 行已含 54..56?
#    搜 (54, 0x430) / (54, 1072) 等 u32 对
for pat, name in [
    (struct.pack('<II', 54, 0x430), 'label (54,0x430)'),
    (struct.pack('<II', 54, 1072), 'avail (54,1072)'),
    (struct.pack('<I', 54), 'u32 54 (loose)'),
]:
    hits, j = [], 0
    while True:
        j = data.find(pat, j)
        if j < 0: break
        hits.append(hex(rt(j))); j += 1
    sys.stdout.write('%-18s -> %s\n' % (name, hits[:8]))

# 4) E148 的 groups 表:34B/组,组记录含 {111, 361, ...};搜 E146 的组表
#    特征:开头 u16=111 的 34B 记录,词 1..3 = (111,361,3200) on E148(903/989 为 E148 的)
#    E146 上应为 (111, ?, 3200) + 902/967。先搜 34B 对齐的 {111, 111, x, 3200}
g = struct.pack('<5H', 111, 111, 0, 0, 3200)  # 模糊:词2/3 未知
hits, j = [], 0
while True:
    j = data.find(struct.pack('<HH', 111, 111), j)
    if j < 0: break
    # 检查 +8 处是否 3200
    if j + 12 <= len(data) and struct.unpack_from('<H', data, j + 8)[0] == 3200:
        hits.append((hex(rt(j)), struct.unpack_from('<8H', data, j)))
    j += 2
sys.stdout.write('\ngroup-111 candidates (u16 x8):\n')
for h in hits[:6]:
    sys.stdout.write('  %s %s\n' % h)
