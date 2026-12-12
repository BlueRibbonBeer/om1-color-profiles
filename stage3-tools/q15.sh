cd /root/dis/base.parts
echo "== 983104 (0xF0160) refs:"; grep -h -w "983104" *.dis | awk -F'\t' '{print $1, $3, $4}' | head -20
