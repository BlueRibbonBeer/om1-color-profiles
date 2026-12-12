cd /root/dis/base.parts
for k in 38248 38249 38250 38251 38253 38254; do
  echo "== $k"; grep -h -w "$k" *.dis | awk -F'\t' '{print $1, $3, $4}' | head -12
done
