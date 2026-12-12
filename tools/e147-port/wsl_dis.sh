#!/bin/bash
# objdump slices of a decoded block in /root/p3.
# usage: bash wsl_dis.sh <tag> <runtime addr> <len> [<addr> <len> ...]
# tag: port | e146 | e147 | e143 (main blocks, runtime = offset + 0x60021020)
#      or <tag>_blk3 (block 3, runtime = offset, base 0)
I=$1; shift
IMG=/root/p3/$I.bin
[ -f "$IMG" ] || { echo "no image $IMG" >&2; exit 1; }
case "$I" in *_blk3) B=0 ;; *) B=$((0x60021020)) ;; esac
mkdir -p /tmp/p3
while [ $# -ge 2 ]; do
  a=$(( $1 )); n=$(( $2 ))
  dd if="$IMG" of=/tmp/p3/slice-$$.bin bs=1 skip=$((a - B)) count=$n status=none
  echo "--- $I 0x$(printf %x $a) +0x$(printf %x $n) ---"
  /root/mn10300-bin/mn10300-objdump -D -b binary -m mn10300 --insn-width=16 --adjust-vma=$a /tmp/p3/slice-$$.bin 2>/dev/null | tail -n +8
  rm -f /tmp/p3/slice-$$.bin
  shift 2
done
