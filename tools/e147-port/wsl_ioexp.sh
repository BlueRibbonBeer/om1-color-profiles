#!/bin/bash
# What om-emu's model table records about IO expanders / key input per build (E143, E14P/E146, E147).
F=/root/om-emu/emu/src/fw/models.mjs
echo "=== model entries start at:"; grep -n "^  E[0-9A-Z]*: {" $F
echo "=== IO-expander mentions (line: text):"; grep -n -i "ioexp\|expander" $F | cut -c1-210
echo
for r in "186,200" "648,662" "779,790" "896,904"; do
  echo "=== lines $r"; sed -n "${r}p" $F | cut -c1-340
done
