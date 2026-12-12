#!/bin/bash
# Start the cp3g build's E14P instance on port 8903 (debug token cp8903).
#   MSYS_NO_PATHCONV=1 wsl -u root -- bash /mnt/c/Users/Administrator/Desktop/OMS/stage0-tools/wsl_cp3g_start.sh [main.bin]
# Token: cp3g8903 (the project convention; the browser link is http://127.0.0.1:18903/?t=cp3g8903 ).
# The optional argument lets the same script serve a later stage-2 build (default: cp3g).
cd /root/om-emu || exit 1
export PATH="/root/node-v26.11.1-linux-x64/bin:$PATH"
MAIN=${1:-/root/fw/e14p-cp3g-main.bin}
if curl -s --noproxy '*' -m 2 http://127.0.0.1:8903/api/status >/dev/null 2>&1; then echo "port 8903 already answers: not starting another"; exit 1; fi
echo "starting 8903 with $MAIN"
OM_FW_DIR=/root/fw OM_EMU_MODEL=E14P OM_EMU_PLAY_TOKEN=cp3g8903 exec node emu/bin/play.mjs --port 8903 --main "$MAIN" --start menu --tab 1,2,1 \
  --debug-api --x-mutant no-host-check --nvram off
