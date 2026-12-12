#!/bin/bash
# print a disassembly address range:  rng.sh <start-hex> <end-hex> [dis-file]
# (addresses are compared as strings: an "e" followed by digits would read as an exponent)
F=${3:-${DIS:-/root/dis/base.dis}}
awk -F'\t' -v s="$1" -v e="$2" '{split($1,a,":"); addr=a[1] "";
  if (addr >= s && addr <= e) print $0}' "$F" | cut -c1-92
