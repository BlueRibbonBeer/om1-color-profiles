#!/bin/bash
# CC2: assemble + link + split the hook sections for one variant.  usage: MSYS_NO_PATHCONV=1 wsl -u root -- bash asm_cc2.sh <a|b>
#   a = NODE 0 (the request block alone), b = NODE 1 (and the engine moved to node 11)
set -u
V=${1:-b}
case "$V" in a) NODE=0; W=/tmp/cc2a ;; b) NODE=1; W=/tmp/cc2b ;; *) echo "variant a or b"; exit 1 ;; esac
TC=/root/binutils-2.43
SRC=/mnt/c/Users/Administrator/Desktop/OMS/stage3-tools/cc2
rm -rf $W; mkdir -p $W/build
cp $SRC/cc2.s $SRC/cc2.ld $W/ || exit 1
cd $W
$TC/gas/as-new --defsym NODE=$NODE -o x.o cc2.s || { echo "AS FAILED"; exit 1; }
$TC/ld/ld-new -T cc2.ld -o x.elf x.o || { echo "LD FAILED"; exit 1; }
for s in hookP hookM hookS hookG hookA text; do
  $TC/binutils/objcopy -O binary -j .$s x.elf build/$s.bin || { echo "OBJCOPY $s FAILED"; exit 1; }
done
$TC/binutils/objdump -d x.elf > build/cc2.dis.txt 2>&1
mkdir -p $SRC/build-$V && cp build/*.bin build/cc2.dis.txt $SRC/build-$V/
ls -la build/*.bin | awk '{print $5, $9}'
echo "variant $V (NODE=$NODE): hookP $(stat -c %s build/hookP.bin) B, hookM $(stat -c %s build/hookM.bin) B, hookS $(stat -c %s build/hookS.bin) B, hookG $(stat -c %s build/hookG.bin) B, text $(stat -c %s build/text.bin) B (the cave holds 1349)"
