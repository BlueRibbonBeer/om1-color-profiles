cd /root/dis/base.parts
for k in 61a94704 61a7755e 61a75f4a 61a777a8 61a946e0 61a75c53 61a73ab7 61a73a90; do
  echo "== $k"; grep -h -w "$k" *.dis | awk -F'\t' '{print $1, $2, $3, $4}' | head -8
done
