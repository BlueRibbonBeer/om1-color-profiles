#!/bin/bash
# side-by-side disassembly stock vs a build at given sites
#   bash cmp_sites.sh <build.bin> <addr> [addr...]
BIN=$1; shift
for A in "$@"; do
  S=$((A-10)); E=$((A+18))
  echo "=== $A"
  /root/mn10300-bin/mn10300-objdump -D -b binary -m mn10300 --adjust-vma=0x60021020 --start-address=$S --stop-address=$E /root/stk.bin 2>/dev/null | grep -E "^ *6" | awk -F"\t" "{print \$1, \$3}" > /tmp/a.txt
  /root/mn10300-bin/mn10300-objdump -D -b binary -m mn10300 --adjust-vma=0x60021020 --start-address=$S --stop-address=$E "$BIN" 2>/dev/null | grep -E "^ *6" | awk -F"\t" "{print \$3}" > /tmp/b.txt
  paste /tmp/a.txt /tmp/b.txt
done
