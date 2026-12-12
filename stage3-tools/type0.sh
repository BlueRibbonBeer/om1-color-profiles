#!/bin/bash
echo "=== view type 0 impl 0x611a23c4 (the wheel's views) ==="
awk -F'\t' '{split($1,a,":"); addr=a[1];
  if (addr >= "611a23c4" && addr <= "611a24a0") print $0}' /tmp/fix9.dis | cut -c1-88
