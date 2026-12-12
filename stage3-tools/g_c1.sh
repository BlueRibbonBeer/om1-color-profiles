F=/root/dis/base.dis
for k in 38252 37719 37694 37689 63153 63210 63281 1892; do
  echo "== $k: $(grep -c -w "$k" $F) refs"
  grep -w "$k" $F | cut -c1-80 | awk '{print $1}' | tr '\n' ' ' | fold -w 200
  echo
done
