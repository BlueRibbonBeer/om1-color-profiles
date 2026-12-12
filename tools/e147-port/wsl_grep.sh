#!/bin/bash
# usage: wsl_grep.sh  (reads patterns below) - where om-emu keys tables by model code
cd /root/om-emu/emu
echo "--- files mentioning E14P (count of lines):"; grep -rlIE "E14P" src bin host checks 2>/dev/null | while read f; do printf "%6d %s\n" "$(grep -cE 'E14P' "$f")" "$f"; done
echo "--- files mentioning E147:"; grep -rlIE "\bE147\b" src bin host 2>/dev/null | while read f; do printf "%6d %s\n" "$(grep -cE '\bE147\b' "$f")" "$f"; done
echo "--- lines with E14P outside models.mjs:"; grep -rnE "E14P" src bin host 2>/dev/null | grep -v "src/fw/models.mjs" | cut -c1-200
echo "--- how E148 / port_via is used:"; grep -rnE "port_via" src bin host 2>/dev/null | cut -c1-220 | head -20
