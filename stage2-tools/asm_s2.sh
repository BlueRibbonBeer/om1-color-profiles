#!/bin/bash
# stage 2: assemble + link the new code (one source, one linker script).  From Windows:
#   MSYS_NO_PATHCONV=1 wsl -u root -- bash /mnt/c/Users/Administrator/Desktop/OMS/stage2-tools/asm_s2.sh <name>
# source <OMS>/stage2-tools/<name>.s, linker script <OMS>/stage2-tools/build/<name>.gen.ld (build_h2.py writes it);
# results in <OMS>/stage2-tools/build/: <name>.bin, <name>.dis.txt
set -u
NAME=$1
TC=/root/binutils-2.43
SRC=/mnt/c/Users/Administrator/Desktop/OMS/stage2-tools
W=/tmp/s2-$NAME; rm -rf $W; mkdir -p $W
cp $SRC/$NAME.s $W/ || exit 1
cp $SRC/build/$NAME.gen.ld $W/$NAME.ld || exit 1
cd $W
$TC/gas/as-new -o x.o $NAME.s || { echo "AS FAILED"; exit 1; }
$TC/ld/ld-new -T $NAME.ld -o x.elf x.o || { echo "LD FAILED"; exit 1; }
$TC/binutils/objcopy -O binary -j .text x.elf $NAME.bin
$TC/binutils/objdump -d x.elf > $NAME.dis.txt 2>&1
$TC/binutils/objdump -r x.o > $NAME.reloc.txt 2>&1
mkdir -p $SRC/build
cp $NAME.bin $NAME.dis.txt $NAME.reloc.txt $SRC/build/
echo "$NAME: $(stat -c %s $NAME.bin) bytes"
cat $NAME.dis.txt
