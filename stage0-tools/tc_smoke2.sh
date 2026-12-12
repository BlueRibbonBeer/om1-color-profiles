#!/bin/bash
# stage 0 toolchain round-trip test: assemble -> link at the firmware address -> objcopy -> compare with the image
set -u
TC=/root/binutils-2.43
W=/tmp/tcsmoke2; rm -rf $W; mkdir -p $W
cp /mnt/c/Users/Administrator/Desktop/OMS/stage0-tools/tc/smoke2.s /mnt/c/Users/Administrator/Desktop/OMS/stage0-tools/tc/smoke2.ld $W/
cd $W
$TC/gas/as-new -o s.o smoke2.s || exit 1
$TC/ld/ld-new -T smoke2.ld -o s.elf s.o || exit 1
$TC/binutils/objcopy -O binary -j .text s.elf s.bin || exit 1
# the stock E146 main block's bytes at the same offset (runtime - 0x60021020)
IMG=/root/fw/e143port-stock.bin
OFF=$((0x608fd3dc - 0x60021020))
N=$(stat -c %s s.bin)
dd if=$IMG bs=1 skip=$OFF count=$N status=none of=fw.bin
echo "assembled $N bytes; firmware bytes at the same address:"
if cmp -s s.bin fw.bin; then echo "RESULT: IDENTICAL (byte for byte)"; else echo "RESULT: DIFFERENT"; cmp -l s.bin fw.bin | head; xxd s.bin | head -4; xxd fw.bin | head -4; fi
echo "--- objdump of the linked object ---"
$TC/binutils/objdump -d s.elf | tail -n +7 | sed -n 1,26p
echo "--- symbol table (nm) ---"
$TC/binutils/nm-new s.elf
