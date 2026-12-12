#!/bin/bash
# writer call sites per region: CC editor 611a-611c, wheel 6002d-6002f, all others count
grep "603e94bd" /tmp/fix6.dis > /tmp/wr.txt
echo "=== CC region (611a/611b/611c) ==="
grep -E "^611[abc]" /tmp/wr.txt | cut -c1-60
echo "=== wheel region (6002d/6002e/6002f) ==="
grep -E "^6002[def]" /tmp/wr.txt | cut -c1-60
echo "=== counts by 4-hex prefix ==="
cut -c1-4 /tmp/wr.txt | sort | uniq -c | sort -rn | head -25
echo "=== handler table 60a09494.. ==="
grep -E "^60a094(9[4-9a-f]|a[0-9b-f]):" /tmp/fix6.dis | head -12
