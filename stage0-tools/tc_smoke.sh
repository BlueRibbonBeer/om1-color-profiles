#!/bin/bash
# stage 0 toolchain smoke test.  usage: bash tc_smoke.sh   (assembles stage0-tools/tc/smoke.s)
set -u
TC=/root/binutils-2.43
W=/tmp/tcsmoke
rm -rf $W && mkdir -p $W && cp /mnt/c/Users/Administrator/Desktop/OMS/stage0-tools/tc/smoke.s /mnt/c/Users/Administrator/Desktop/OMS/stage0-tools/tc/smoke.ld $W/
cd $W
AS=$TC/gas/as-new; LD=$TC/ld/ld-new; OC=$TC/binutils/objcopy; OD=$TC/binutils/objdump
$AS --version | head -1; $LD --version | head -1; $OC --version | head -1
echo "--- as ---"
$AS -o smoke.o smoke.s; echo "as exit=$?"
[ -f smoke.o ] || exit 1
echo "--- ld ---"
$LD -T smoke.ld -o smoke.elf smoke.o; echo "ld exit=$?"
[ -f smoke.elf ] || exit 1
$OC -O binary -j .text smoke.elf smoke.bin; echo "objcopy exit=$?"
echo "--- objdump -D of the linked ELF ---"
$OD -D smoke.elf 2>&1
echo "--- same bytes, objdump -b binary -m mn10300 (the form PITFALLS uses) ---"
$OD -D -b binary -m mn10300 --adjust-vma=0x60a00000 smoke.bin 2>&1 | tail -n +8
echo "--- raw bytes ---"
xxd smoke.bin
