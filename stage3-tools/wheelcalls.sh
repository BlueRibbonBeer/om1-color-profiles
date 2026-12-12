#!/bin/bash
echo "=== all call/jmp targets from Gemini's wheel region 6002d800-6002f200 ==="
awk -F'\t' '{split($1,a,":"); addr=a[1];
  if (addr >= "6002d800" && addr <= "6002f200") {
    if ($0 ~ /call|jmp/) { for(i=1;i<=NF;i++) if($i ~ /^0x[0-9a-f]+$/ && $i !~ /^0x6002/) print addr, $i }
  }}' /tmp/fix6.dis | sort -k2 | uniq -c -f1 | sort -rn | head -30
echo
echo "=== call sites of the raw-set 0x603ea63f: CC region and wheel region ==="
grep "603ea63f" /tmp/fix6.dis | grep -E "^61|^6002" | cut -c1-70 | head -20
echo
echo "=== call sites of UI-setter candidates near 0x603ea5xx-0x603ea7xx in wheel/CC regions ==="
grep -E "call.*0x603ea[0-9a-f]{3}" /tmp/fix6.dis | grep -E "^6002|^611a|^611b|^611c" | cut -c1-70 | head -20
