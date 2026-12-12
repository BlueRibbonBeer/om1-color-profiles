cd /root/dis/base.parts
echo "== stores to +108 (byte) / +106 / +104 near the mode block"
grep -h -E "movbu[[:space:]]+d[0-3],\(108,a[0-3]\)" *.dis | awk -F'\t' '{print $1, $3, $4}' | head -40
