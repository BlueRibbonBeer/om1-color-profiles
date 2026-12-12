cd /root/om-emu
grep -rn "setting" emu --include=*.mjs -l 2>/dev/null | grep -v host | head -8
f=$(grep -rln "op === 'setting'\|case 'setting':" emu --include=*.mjs 2>/dev/null | grep -v host | head -1); echo "file: $f"
grep -n -A16 "case 'setting':\|op === 'setting'" $f | head -45
