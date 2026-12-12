#!/bin/bash
# A play instance of one main block WITH a settings file (for the "does it survive power-off" test).
#   MSYS_NO_PATHCONV=1 wsl -u root -- bash /mnt/c/Users/Administrator/Desktop/OMS/stage2-tools/wsl_nv.sh <port> <token> <main under /root/fw> <nvram file under /root/fw>
PORT=$1; TOK=$2; MAIN=$3; NV=$4
cd /root/om-emu || exit 1
export PATH="/root/node-v26.11.1-linux-x64/bin:$PATH"
if curl -s --noproxy '*' -m 2 http://127.0.0.1:$PORT/api/status >/dev/null 2>&1; then echo "port $PORT already answers: not starting another"; exit 1; fi
OM_FW_DIR=/root/fw OM_EMU_MODEL=E14P OM_EMU_PLAY_TOKEN=$TOK exec node emu/bin/play.mjs --port $PORT --main /root/fw/$MAIN --start menu --tab 1,2,1 \
  --debug-api --x-mutant no-host-check --nvram /root/fw/$NV
