#!/bin/bash
echo "=== all 'add 921,d0' (fa c0 99 03) sites ==="
grep -n "fa c0 99 03" /tmp/fix6.dis | cut -c1-80
echo "=== all 'add 909,d0' (fa c0 8d 03) sites ==="
grep -n "fa c0 8d 03" /tmp/fix6.dis | cut -c1-80 | head -10
echo "=== the wheel ctor region 6002d90d-6002d960 ==="
awk -F'\t' '{split($1,a,":"); addr=a[1];
  if (addr >= "6002d90d" && addr <= "6002d975") print $0}' /tmp/fix6.dis | cut -c1-75
