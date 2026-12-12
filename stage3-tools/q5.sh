cd /root/dis/base.parts
echo "== stores to 37689 / 38216 / 37719"
grep -h -E "movbu[[:space:]]+d[0-3],\((37689|38216|37719)," *.dis | awk -F'\t' '{print $1, $3, $4}'
echo "== raw record rows: search E146 record arrays for CC row"
