cd /root/dis/base.parts
for f in 60539904 60539905 60539906 60539907 60539908 60539909 6053990a 6053990b; do
  grep -h "call[[:space:]]*0x$f" *.dis | awk -F'\t' -v f=$f '{print f, "<-", $1}'
done
