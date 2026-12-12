#!/bin/bash
echo "=== view builder 0x6118b93e ==="
awk -F'\t' '{split($1,a,":"); addr=a[1];
  if (addr >= "6118b93e" && addr <= "6118ba60") print $0}' /tmp/fix9.dis | cut -c1-88
