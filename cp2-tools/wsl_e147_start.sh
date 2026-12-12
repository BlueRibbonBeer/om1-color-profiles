#!/bin/bash
# Start a stock OM-3 (E147) reference instance of om-emu on port 8905 (debug token: e147).
# Run from Windows:  wsl -u root -- bash /mnt/c/Users/Administrator/Desktop/OMS/cp2-tools/wsl_e147_start.sh
# WSL here has a 4 GB cap: at most 2 emulator instances at once (PITFALLS.md #20).
cd /root/om-emu || exit 1
export PATH="/root/node-v26.11.1-linux-x64/bin:$PATH"
OM_EMU_MODEL=E147 OM_EMU_PLAY_TOKEN=e147 exec node emu/bin/play.mjs --port 8905 --start menu --tab 1,2,1 --debug-api --x-mutant no-host-check --nvram off
