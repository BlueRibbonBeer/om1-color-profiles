#!/bin/bash
echo "=== vt0 dispatcher 0x6118ba0a ==="
awk -F'\t' '{split($1,a,":"); addr=a[1];
  if (addr >= "6118ba0a" && addr <= "6118ba80") print $0}' /tmp/fix9.dis | cut -c1-88
