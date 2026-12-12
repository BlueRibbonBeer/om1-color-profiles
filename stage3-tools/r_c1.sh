F=${DIS:-/root/dis/base.dis}
r() { awk -F'\t' -v s="$1" -v e="$2" '{split($1,a,":"); addr=a[1] ""; if (addr >= s && addr <= e) print $0}' "$F" | cut -c1-100; }
echo "== caller 0x60539b60..0x60539c40"; r 60539b60 60539c40
echo "== lookup 0x6053a0cd"; r 6053a0a0 6053a160
echo "== lock 0x6054d509"; r 6054d4f0 6054d540
