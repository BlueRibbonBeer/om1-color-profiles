#!/bin/bash
awk -F'\t' '{split($1,a,":"); addr=a[1];
  if (addr >= "6002d943" && addr <= "6002d975") print $0}' /tmp/fix6.dis | cut -c1-78
