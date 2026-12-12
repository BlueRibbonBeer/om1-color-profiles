#!/bin/bash
# GNU objdump (mn10300-elf, binutils 2.43) over a slice of the stock E14P main block.
# usage: od.sh <hexaddr> <hexbytecount> [<hexaddr> <hexbytecount> ...]
IMG=/root/om-emu/unpacked/E14P/OLY_E_14P_9999_0000_0000.BIN.blk00000000.OE.0100.bin
B=$((0x60021020))
mkdir -p /tmp/p0
while [ $# -ge 2 ]; do
  a=$(( $1 ))
  n=$(( $2 ))
  dd if="$IMG" of=/tmp/p0/slice.bin bs=1 skip=$((a - B)) count=$n status=none
  echo "--- $(printf '0x%x +0x%x' $a $n) ---"
  /root/mn10300-objdump -D -b binary -m mn10300 --adjust-vma=$a /tmp/p0/slice.bin | tail -n +8
  shift 2
done
