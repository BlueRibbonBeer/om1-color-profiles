#!/bin/bash
echo "=== wheel input handlers 0x6002d9ed-0x6002dac0 ==="
awk -F'\t' '{split($1,a,":"); addr=a[1];
  if (addr >= "6002d9ed" && addr <= "6002dac0") print $0}' /tmp/fix9.dis | cut -c1-88
