cd /root/dis/base.parts
echo "== refs to table 0x6063b8a8..0x6063ba48"
grep -h -E "6063b(8a|8b|8c|8d|8e|8f|9[0-9a-f]|a[0-4])[0-9a-f]" *.dis | awk -F'\t' '$3 ~ /mov|add|cmp/ {print $1, $2, $3, $4}' | head -30
echo "== refs to 38216"
grep -h -w "38216" *.dis | awk -F'\t' '{print $1, $2, $3, $4}' | head -40
