#!/bin/bash
# An E14P play instance that keeps the camera's settings in a file (stage 0, the Q5 rollback simulation).
# usage (own background task): wsl -u root -- bash wsl_play_nvram.sh <port> <token> <cp2|stock> <nvram file>
PORT=$1; TOK=$2; WHAT=$3; NV=$4
cd /root/om-emu || exit 1
export PATH="/root/node-v26.11.1-linux-x64/bin:$PATH"
if curl -s --noproxy '*' -m 2 http://127.0.0.1:$PORT/api/status >/dev/null 2>&1; then echo "port $PORT already answers: not starting another"; exit 1; fi
MAIN=""
[ "$WHAT" = cp2 ] && MAIN="--main /root/fw/e14p-cp2-main.bin"
OM_FW_DIR=/root/fw OM_EMU_MODEL=E14P OM_EMU_PLAY_TOKEN=$TOK exec node emu/bin/play.mjs --port $PORT $MAIN --start menu --tab 1,2,1 \
  --debug-api --x-mutant no-host-check --nvram "$NV"
