#!/bin/bash
# disassemble slices of /root/s0 images:  w.sh <image> <runtime addr> <len> [...]   (--insn-width=16: one line per instruction)
I=$1; shift
IMG=/root/s0/$I.bin
[ -f "$IMG" ] || { echo "no image $IMG" >&2; exit 1; }
B=$((0x60021020))
mkdir -p /tmp/s0
while [ $# -ge 2 ]; do
  a=$(( $1 )); n=$(( $2 ))
  dd if="$IMG" of=/tmp/s0/slice-$$.bin bs=1 skip=$((a - B)) count=$n status=none
  echo "--- $I 0x$(printf %x $a) +0x$(printf %x $n) ---"
  /root/mn10300-bin/mn10300-objdump -D -b binary -m mn10300 --insn-width=16 --adjust-vma=$a /tmp/s0/slice-$$.bin 2>/dev/null | tail -n +8
  rm -f /tmp/s0/slice-$$.bin
  shift 2
done
