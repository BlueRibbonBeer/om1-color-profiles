#!/bin/bash
# An E14P play instance with a given main block (stage 1 tests).  Run as its own background task.
#   usage: wsl -u root -- bash wsl_play.sh <port> <token> <main block file name under /root/fw> [extra play.mjs args]
PORT=$1; TOK=$2; MAIN=$3; shift 3
cd /root/om-emu || exit 1
export PATH="/root/node-v26.11.1-linux-x64/bin:$PATH"
if curl -s --noproxy '*' -m 2 http://127.0.0.1:$PORT/api/status >/dev/null 2>&1; then echo "port $PORT already answers: not starting another"; exit 1; fi
n=$(ps -eo cmd | grep -c '[p]lay.mjs'); if [ "$n" -ge 2 ]; then echo "$n play instances already run: WSL has a 4 GB cap, two at most"; exit 1; fi
OM_FW_DIR=/root/fw OM_EMU_MODEL=E14P OM_EMU_PLAY_TOKEN=$TOK exec node emu/bin/play.mjs --port $PORT --main /root/fw/$MAIN --start menu --tab 1,2,1 \
  --debug-api --x-mutant no-host-check --nvram off "$@"
