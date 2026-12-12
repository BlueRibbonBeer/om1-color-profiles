#!/bin/bash
# pr.sh <start-hex> <end-hex> [...] : full-width range print (no cut) from the split disassembly
P=${PARTS:-/root/dis/base.parts}
while [ $# -ge 2 ]; do
  s=$1; e=$2; shift 2
  echo "== $s..$e"
  for ((p = 16#${s:0:4}; p <= 16#${e:0:4}; p++)); do
    f=$P/$(printf '%04x' $p).dis
    [ -f "$f" ] && awk -F'\t' -v s="$s" -v e="$e" '{split($1,a,":"); addr=a[1] ""; if (addr >= s && addr <= e) print $0}' "$f"
  done | sed -e 's/\t/ /g' -e 's/  */ /g'
done
