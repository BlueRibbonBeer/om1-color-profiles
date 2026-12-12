#!/bin/bash
# objdump slices of images in /root/s0 (e146 / e147 / e143 stock main blocks with runtime addresses)
I=$1; shift
IMG=/root/s0/$I.bin
B=$((0x60021020))
mkdir -p /tmp/p3
while [ $# -ge 2 ]; do
  a=$(( $1 )); n=$(( $2 ))
  dd if="$IMG" of=/tmp/p3/sl-$$.bin bs=1 skip=$((a - B)) count=$n status=none
  echo "--- $I 0x$(printf %x $a) +0x$(printf %x $n) ---"
  /root/mn10300-bin/mn10300-objdump -D -b binary -m mn10300 --insn-width=16 --adjust-vma=$a /tmp/p3/sl-$$.bin 2>/dev/null | tail -n +8
  rm -f /tmp/p3/sl-$$.bin
  shift 2
done
