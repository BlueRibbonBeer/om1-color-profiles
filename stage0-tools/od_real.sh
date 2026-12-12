#!/bin/bash
# objdump on a real E146 routine: the focus-stacking check at 0x608fd3dc (PITFALLS section 4), stock main block
IMG=/root/fw/e143port-stock.bin
B=$((0x60021020))
A=$((0x608fd3dc)); N=176
mkdir -p /tmp/s0
dd if=$IMG of=/tmp/s0/slice.bin bs=1 skip=$((A - B)) count=$N status=none
echo "sha256 of image: $(sha256sum < $IMG | cut -c1-16)"
echo "--- objdump -b binary -m mn10300 ---"
/root/mn10300-bin/mn10300-objdump -D -b binary -m mn10300 --adjust-vma=$A /tmp/s0/slice.bin | tail -n +8 | cut -c1-70
echo "--- objdump -b binary -m mn10300:am33 (if accepted) ---"
/root/mn10300-bin/mn10300-objdump -D -b binary -m mn10300:am33 --adjust-vma=$A /tmp/s0/slice.bin 2>&1 | tail -n +8 | cut -c1-70 | head -12
