cd /root/dis/base.parts
echo "== callers of loader 0x6053a86d / apply 0x60539d1c / lookup 0x6053a0cd / packer-entry candidates"
for f in 6053a86d 6053a0cd 60539a90 60539900 60539910 60539920 60539930; do
  echo "-- $f: $(grep -h -c "call[[:space:]]*0x$f" *.dis | paste -sd+ | bc)"
  grep -h -B0 "call[[:space:]]*0x$f" *.dis | awk -F'\t' '{print $1}' | tr '\n' ' '; echo
done
echo "== function heads just before 0x60539900"
grep -h -E "^60539(8[c-f][0-9a-f]|90[0-9a-f]):" 6053.dis | grep -E "retf|ret[[:space:]]" | tail -5
