cd /root/om-emu
grep -n -A26 "_setting(q) {" emu/src/debug/live.mjs | head -50
grep -rn "min\b.*max\|range" emu/src/fw/settings*.mjs 2>/dev/null | head -10
ls emu/src/fw | head -40
