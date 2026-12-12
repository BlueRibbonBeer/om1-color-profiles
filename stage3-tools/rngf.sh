#!/bin/bash
# fast range print from the split disassembly:  rngf.sh <start-hex> <end-hex> [...]   (pairs; each pair prints "== start..end")
# parts: /root/dis/<base>.parts/<first 4 hex digits>.dis   (made by split_dis.sh)
P=${PARTS:-/root/dis/base.parts}
W=${CUT:-100}
while [ $# -ge 2 ]; do
  s=$1; e=$2; shift 2
  echo "== $s..$e"
  for ((p = 16#${s:0:4}; p <= 16#${e:0:4}; p++)); do
    f=$P/$(printf '%04x' $p).dis
    [ -f "$f" ] && awk -F'\t' -v s="$s" -v e="$e" '{split($1,a,":"); addr=a[1] ""; if (addr >= s && addr <= e) print $0}' "$f"
  done | cut -c1-$W
done
