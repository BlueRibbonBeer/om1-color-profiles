#!/bin/bash
# objdump over slices of a main block in /root/s0 (runtime addresses, base 0x60021020).  Raw text; stage0-tools/dis.py merges lines.
# usage: dis.sh <e146|e146cp2|e147|e143> <addr> <len> [<addr> <len> ...]
I=$1; shift
IMG=/root/s0/$I.bin
[ -f "$IMG" ] || { echo "no image $IMG" >&2; exit 1; }
B=$((0x60021020))
mkdir -p /tmp/s0
while [ $# -ge 2 ]; do
  a=$(( $1 )); n=$(( $2 ))
  if [ $a -lt $B ] || [ $((a - B + n)) -gt 33554368 ]; then echo "--- $I 0x$(printf %x $a) +0x$(printf %x $n): outside the main block ---"; shift 2; continue; fi
  dd if="$IMG" of=/tmp/s0/slice-$$.bin bs=1 skip=$((a - B)) count=$n status=none
  echo "--- $I 0x$(printf %x $a) +0x$(printf %x $n) ---"
  /root/mn10300-bin/mn10300-objdump -D -b binary -m mn10300 --insn-width=16 --adjust-vma=$a /tmp/s0/slice-$$.bin 2>/dev/null | tail -n +8
  rm -f /tmp/s0/slice-$$.bin
  shift 2
done
