#!/bin/bash
# (WSL) aligned-start search with om-emu's decoder for runtime addresses given on the command line
export PATH="/root/node-v26.11.1-linux-x64/bin:$PATH"
cd /root/om-emu
for a in "$@"; do
  OM_EMU_MODEL=E14P node /root/p0/disback.mjs "$a" 160 0 1 2>&1 | head -1
done
