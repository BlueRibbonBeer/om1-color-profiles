#!/bin/bash
# Linear objdump of whole code regions of the stock E14P main block into /tmp/p0/dis-*.txt
# (run once; grep the result for immediates).  Regions are chosen to start at function boundaries.
IMG=/root/om-emu/unpacked/E14P/OLY_E_14P_9999_0000_0000.BIN.blk00000000.OE.0100.bin
B=$((0x60021020))
mkdir -p /tmp/p0
dump() { # name start count
  dd if="$IMG" of=/tmp/p0/$1.bin bs=1 skip=$(( $2 - B )) count=$3 status=none
  /root/mn10300-objdump -D -b binary -m mn10300 --adjust-vma=$2 /tmp/p0/$1.bin > /tmp/p0/dis-$1.txt 2>/dev/null
  echo "$1: $(wc -l < /tmp/p0/dis-$1.txt) lines"
}
dump gui 0x61050000 $((0x280000))
dump set 0x603c0000 $((0x50000))
