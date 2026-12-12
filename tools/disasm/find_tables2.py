import sys, struct
data = open('E1439999.blk0.bin', 'rb').read()
BASE = 0x60021020
def rt(off): return off + BASE
def at(addr): return addr - BASE

# a) 组 111 完整记录(34B = 17 × u16)
a = at(0x605a50b6)
r = struct.unpack_from('<17H', data, a)
sys.stdout.write('group 111 record: %s\n\n' % (r,))

# b) 扫描 "u32 111 + {count, ptr}" 形态的描述符(轮播/标签表)
hits = []
pat = struct.pack('<I', 111)
j = 0
while True:
    j = data.find(pat, j)
    if j < 0: break
    cnt, ptr = struct.unpack_from('<II', data, j + 4)
    if 30 <= cnt <= 60 and BASE <= ptr < BASE + len(data):
        # 指向的表前两行
        p0, p1 = struct.unpack_from('<II', data, at(ptr))
        hits.append((hex(rt(j)), cnt, hex(ptr), (hex(p0), hex(p1))))
    j += 4
sys.stdout.write('sid-111 descriptors {count,ptr}:\n')
for h in hits:
    sys.stdout.write('  @%s count=%d -> %s first-row %s\n' % h)

# c) 可用性表:E148 形态 = 8B 行 {u32 mode, u16 id, u16 0},~53 行,含可见模式不含 54-59
#    扫描:连续 8B 行、首 u32 在 0..62、第三 u32==0 的长游程
best = []
i = 0
while i < len(data) - 8 * 40:
    ok, rows = 0, []
    k = i
    while k + 8 <= len(data):
        m, w = struct.unpack_from('<IH', data, k)
        if m <= 200 and w != 0:
            rows.append((m, w)); ok += 1; k += 8
        else:
            break
    if ok >= 30:
        modes = [m for m, w in rows]
        has5459 = any(54 <= m <= 59 for m in modes)
        best.append((hex(rt(i)), ok, modes[:12], has5459))
        i = k
    else:
        i += 4
sys.stdout.write('\navailability-like tables (>=30 rows of {mode,id}):\n')
for b in best[:10]:
    sys.stdout.write('  @%s rows=%d modes=%s contains54-59=%s\n' % b)
