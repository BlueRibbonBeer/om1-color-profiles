#!/bin/bash
echo "=== stock ctor path after the gate (6002d973..) ==="
awk -F'\t' '{split($1,a,":"); addr=a[1];
  if (addr >= "6002d973" && addr <= "6002da10") print $0}' /tmp/fix6.dis | cut -c1-78
echo "=== all 'mov 909,dX' (2d 8d 03) sites ==="
grep -n "2d 8d 03" /tmp/fix6.dis | cut -c1-80 | head -10
