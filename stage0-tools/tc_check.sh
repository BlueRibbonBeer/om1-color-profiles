#!/bin/bash
# stage 0 toolchain: how was binutils configured, what is built already
cd /root/binutils-2.43 || exit 1
echo "--- configure args ---"
grep -m1 "ac_cs_config=" config.status
echo "--- built binaries ---"
ls -la gas/as-new binutils/objcopy binutils/objdump binutils/nm-new binutils/ar 2>&1
ls -la ld/ld-new 2>&1
echo "--- versions ---"
./gas/as-new --version 2>&1 | head -2
./binutils/objcopy --version 2>&1 | head -1
echo "--- ld emulation available? ---"
grep -n "mn10300" ld/configure.tgt | head
echo "--- host tools ---"
for t in bison flex m4 makeinfo texi2any perl pkg-config; do printf '%s: ' "$t"; command -v "$t" || echo MISSING; done
nproc
free -m | sed -n 2p
