#!/bin/bash
echo "=== h1: stock ctor (611aed4a) vs Gemini variant (611aed7a) ==="
awk -F'\t' '{split($1,a,":"); addr=a[1];
  if (addr >= "611aed30" && addr <= "611aee60") print $0}' /tmp/fix8.dis | cut -c1-90
