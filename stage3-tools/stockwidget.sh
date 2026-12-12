#!/bin/bash
echo "=== stock widget ctor 0x612108ee ==="
awk -F'\t' '{split($1,a,":"); addr=a[1];
  if (addr >= "612108ee" && addr <= "61210a00") print $0}' /tmp/fix8.dis | cut -c1-90
