cd /root/om-emu
grep -rn "op === 'setting'\|case 'setting'\|'setting'" emu/*.mjs emu/bin/*.mjs emu/lib/*.mjs 2>/dev/null | head -8
f=$(grep -rln "case 'setting'" emu 2>/dev/null | head -1); echo "file: $f"
[ -n "$f" ] && grep -n -A14 "case 'setting'" $f | head -40
