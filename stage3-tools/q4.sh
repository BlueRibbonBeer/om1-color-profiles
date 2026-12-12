cd /root/dis/base.parts
for k in 909 920 921 932 902 900 901 897 615 616; do
  n=$(grep -h -E "(mov|cmp)[[:space:]]+$k," *.dis | wc -l)
  echo "== $k: $n code refs"
  grep -h -E "(mov|cmp)[[:space:]]+$k," *.dis | awk -F'\t' '{split($1,a,":"); print a[1]}' | tr '\n' ' ' | fold -w 170
  echo
done
