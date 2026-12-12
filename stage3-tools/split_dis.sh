# split a disassembly into per-64K address parts for fast range lookups:  split_dis.sh [dis-file]
F=${1:-/root/dis/base.dis}
D=${F%.dis}.parts
mkdir -p $D
awk -F'\t' '{p=substr($1,1,4); print $0 > "'"$D"'/" p ".dis"}' "$F"
ls $D | wc -l
