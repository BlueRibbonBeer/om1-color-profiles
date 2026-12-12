F=/root/dis/base.dis
r() { echo "== $1..$2"; awk -F'\t' -v s="$1" -v e="$2" '{split($1,a,":"); addr=a[1] ""; if (addr >= s && addr <= e) print $0}' "$F" | cut -c1-100; }
r 60538e90 60538f40
r 60539760 605397d0
r 603df120 603df180
r 60478df0 60478e50
r 618eb150 618eb1d0
