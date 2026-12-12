#!/bin/bash
# stage 1: assemble + link + objcopy one variant.  usage (from Windows): MSYS_NO_PATHCONV=1 wsl -u root -- bash asm.sh <name>
# source: <OMS>/stage1-tools/build/<name>.s (generated from <name>.s by build.py) ; results in <OMS>/stage1-tools/build/: <name>.hook.bin, <name>.code.bin, <name>.dis.txt
set -u
NAME=$1
TC=/root/binutils-2.43
SRC=/mnt/c/Users/Administrator/Desktop/OMS/stage1-tools
W=/tmp/s1-$NAME; rm -rf $W; mkdir -p $W
cp $SRC/build/$NAME.s $SRC/stage1.ld $W/ || exit 1
cd $W
$TC/gas/as-new -o x.o $NAME.s || { echo "AS FAILED"; exit 1; }
$TC/ld/ld-new -T stage1.ld -o x.elf x.o || { echo "LD FAILED"; exit 1; }
$TC/binutils/objcopy -O binary -j .hook x.elf $NAME.hook.bin
$TC/binutils/objcopy -O binary -j .hook2 x.elf $NAME.hook2.bin 2>/dev/null || true
$TC/binutils/objcopy -O binary -j .text x.elf $NAME.code.bin
$TC/binutils/objdump -d x.elf > $NAME.dis.txt 2>&1
$TC/binutils/objdump -r x.o > $NAME.reloc.txt 2>&1
mkdir -p $SRC/build
cp $NAME.hook.bin $NAME.code.bin $NAME.dis.txt $NAME.reloc.txt $SRC/build/
[ -s $NAME.hook2.bin ] && cp $NAME.hook2.bin $SRC/build/
echo "$NAME: hook $(stat -c %s $NAME.hook.bin) bytes; code+data $(stat -c %s $NAME.code.bin) bytes (the cave holds 1349)"
