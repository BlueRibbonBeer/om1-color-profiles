#!/bin/bash
# the cp2 build on 8903 (stage 1 reference instance).  Run as its own background task.
PORT=$1; TOK=$2
cd /root/om-emu || exit 1
export PATH="/root/node-v26.11.1-linux-x64/bin:$PATH"
if curl -s --noproxy '*' -m 2 http://127.0.0.1:$PORT/api/status >/dev/null 2>&1; then echo "port $PORT already answers: not starting another"; exit 1; fi
n=$(ps -eo cmd | grep -c '[p]lay.mjs'); if [ "$n" -ge 2 ]; then echo "$n play instances already run: two at most"; exit 1; fi
OM_FW_DIR=/root/fw OM_EMU_MODEL=E14P OM_EMU_PLAY_TOKEN=$TOK exec node emu/bin/play.mjs --port $PORT --main /root/fw/e14p-cp2-main.bin --start menu --tab 1,2,1 \
  --debug-api --x-mutant no-host-check --nvram off
