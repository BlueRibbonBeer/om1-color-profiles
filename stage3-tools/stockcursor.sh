#!/bin/bash
echo "=== stock cursor handler 0x61211149 ==="
awk -F'\t' '{split($1,a,":"); addr=a[1];
  if (addr >= "61211149" && addr <= "61211260") print $0}' /tmp/fix9.dis | cut -c1-88
