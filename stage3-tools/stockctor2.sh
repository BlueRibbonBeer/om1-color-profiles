#!/bin/bash
echo "=== the stock widget ctor 0x61210878 (the gates' fallback) ==="
awk -F'\t' '{split($1,a,":"); addr=a[1];
  if (addr >= "61210878" && addr <= "61210960") print $0}' /tmp/fix8.dis | cut -c1-78
