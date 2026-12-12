# grep whole words in the split disassembly (fast):  gparts.sh w1 w2 ...
P=${PARTS:-/root/dis/base.parts}
cd $P
for k in "$@"; do
  n=$(grep -h -w -- "$k" *.dis | wc -l)
  echo "== $k: $n"
  grep -h -w -- "$k" *.dis | awk -F'\t' '{split($1,a,":"); print a[1]}' | tr '\n' ' ' | fold -w 180
  echo
done
