#!/bin/bash
set -u
TC=/root/binutils-2.43
W=/tmp/tcsmoke3; rm -rf $W; mkdir -p $W
cp /mnt/c/Users/Administrator/Desktop/OMS/stage0-tools/tc/smoke3.s /mnt/c/Users/Administrator/Desktop/OMS/stage0-tools/tc/smoke3.ld $W/
cd $W
$TC/gas/as-new -o s.o smoke3.s || exit 1
echo "--- relocations the assembler asks for ---"; $TC/binutils/objdump -r s.o | tail -n +5
$TC/ld/ld-new -T smoke3.ld -o s.elf s.o || exit 1
$TC/binutils/objcopy -O binary -j .text s.elf s.bin || exit 1
IMG=/root/fw/e143port-stock.bin; OFF=$((0x608fd3dc - 0x60021020)); N=$(stat -c %s s.bin)
dd if=$IMG bs=1 skip=$OFF count=$N status=none of=fw.bin
echo "assembled $N bytes"
if cmp -s s.bin fw.bin; then echo "RESULT: IDENTICAL to the firmware (byte for byte)"; else echo "RESULT: DIFFERENT at bytes (1-based):"; cmp -l s.bin fw.bin | head -12; fi
echo "--- objdump of the linked object (calls) ---"; $TC/binutils/objdump -d s.elf | grep -E "call|jmp" | sed -n 1,8p
