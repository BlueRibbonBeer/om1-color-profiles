#!/bin/bash
# stage 0 workspace in WSL's ext4 (read-only copies of the firmware images) + whole-image linear disassembly.
# usage: bash s0_setup.sh [dump]      (with "dump": also disassembles E146 and E147 in the background)
S=/root/s0
mkdir -p $S
OMS=/mnt/c/Users/Administrator/Desktop/OMS
[ -f $S/e146.bin ]    || cp $OMS/out-fs1/e143port-patched.bin $S/e146.bin        # E146 v1.3 main block + the fs1 2-byte patch (the base)
[ -f $S/e146cp2.bin ] || cp $OMS/out-fs1/e14p-cp2-main.bin $S/e146cp2.bin        # the current cp2 build's main block
[ -f $S/e147.bin ]    || cp $OMS/e147/blk00000000.OE.0100.bin $S/e147.bin        # OM-3 v1.1 main block
[ -f $S/e143.bin ]    || cp "/root/om-emu/unpacked/E143/OLY_E_143_1900_0000_0000.BIN.blk00000000.OE.0100.bin" $S/e143.bin
ls -la $S
sha256sum $S/*.bin | cut -c1-16,65-
# the cp2 build differs from the base only in data tables and a few immediates
cmp -l $S/e146.bin $S/e146cp2.bin | wc -l
[ "${1:-}" = dump ] || exit 0
for i in e146 e147 e143; do
  [ -f $S/dis-$i.txt ] && continue
  ( nice -n 15 /root/mn10300-bin/mn10300-objdump -D -b binary -m mn10300 --insn-width=16 --adjust-vma=0x60021020 $S/$i.bin > $S/dis-$i.txt.part 2>/dev/null && mv $S/dis-$i.txt.part $S/dis-$i.txt; echo "dump $i done $(date +%T) $(wc -l < $S/dis-$i.txt)" ) &
done
wait
