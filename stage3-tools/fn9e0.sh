#!/bin/bash
echo "=== function around 0x6002d9e0 (dump 0x6002d9b0-0x6002d9f0) ==="
awk -F'\t' '{split($1,a,":"); addr=a[1];
  if (addr >= "6002d9b0" && addr <= "6002d9f0") print $0}' /tmp/fix8.dis | cut -c1-88
echo
echo "=== who references 0x6002d9bd / 0x6002d9c0 (likely fn start)? ==="
grep -n "6002d9b[0-9a-f]\|6002d9c[0-9a-f]" /tmp/fix8.dis | grep -v "^9[0-9]*:6002d9" | cut -c1-88 | head
echo
echo "=== u32 refs to 0x6002d9bd-ish in the image (vtable slots) ==="
cd /root && python3 - << 'EOF'
import struct
BASE = 0x60021020
data = open('/mnt/c/Users/Administrator/Desktop/OMS/out-fs1/e14p-wheel-fix8-main.bin','rb').read()
for target in range(0x6002d9b0, 0x6002d9d0, 2):
    needle = struct.pack('<I', target)
    i = data.find(needle)
    while i >= 0 and i < len(data):
        addr = i + BASE
        if 0x60021020 <= addr < 0x62000000:
            print('u32 0x%08x at 0x%08x' % (target, addr))
        i = data.find(needle, i+1)
EOF
