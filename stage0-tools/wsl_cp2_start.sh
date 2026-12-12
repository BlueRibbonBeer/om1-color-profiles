#!/bin/bash
# Start the cp2 build's E14P instance on port 8903 (debug token cp8903), as PITFALLS.md's restart manual 0b has it.
# Run as its own background task:  MSYS_NO_PATHCONV=1 wsl -u root -- bash /mnt/c/Users/Administrator/Desktop/OMS/stage0-tools/wsl_cp2_start.sh
cd /root/om-emu || exit 1
export PATH="/root/node-v26.11.1-linux-x64/bin:$PATH"
# refuse if an instance is already up (WSL here has a 4 GB cap: two at most)
if curl -s --noproxy '*' -m 2 http://127.0.0.1:8903/api/status >/dev/null 2>&1; then echo "port 8903 already answers: not starting another"; exit 1; fi
OM_FW_DIR=/root/fw OM_EMU_MODEL=E14P OM_EMU_PLAY_TOKEN=cp8903 exec node emu/bin/play.mjs --port 8903 --main /root/fw/e14p-cp2-main.bin --start menu --tab 1,2,1 \
  --debug-api --x-mutant no-host-check --nvram off
