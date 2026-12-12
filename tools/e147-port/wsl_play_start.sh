#!/bin/bash
# Start an om-emu play instance for the E147-on-E143 port (run as its own background task; it dies with the
# session that started it, PITFALLS.md #36).  The model stays E147 (the code is OM-3's, so all of the lab's
# E147 tables apply); OM_EMU_E147_PORT=1 makes the model use the port's sound-area facts and the port
# container's own files (unpacked/E14Q, made by wsl_unpack.sh), so the run sees the container's heads.
#   MSYS_NO_PATHCONV=1 wsl -u root -- bash /mnt/c/Users/Administrator/Desktop/OMS/e147port-tools/wsl_play_start.sh [PORT] [TOKEN] [SCPU]
# defaults: PORT=8906  TOKEN=e147p   (browser: http://127.0.0.1:18906/?t=e147p through wsl_relay.sh)
# SCPU: scripted (default; the sub-CPU is acted from scripts, as for stock OM-3 -- NOT what the camera has)
#       om1     the OM-1's SCPU image run in low-level emulation, i.e. the port container's real combination
PORT=${1:-8906}
TOKEN=${2:-e147p}
SCPU=${3:-scripted}
cd /root/om-emu || exit 1
export PATH="/root/node-v26.11.1-linux-x64/bin:$PATH"
if curl -s --noproxy '*' -m 2 "http://127.0.0.1:$PORT/api/status" >/dev/null 2>&1; then echo "port $PORT already answers: not starting another"; exit 1; fi
[ -f /root/p3/e147port-model.env ] || { echo "no /root/p3/e147port-model.env: run wsl_unpack.sh first"; exit 1; }
set -a; . /root/p3/e147port-model.env; set +a
export OM_EMU_E147_PORT=1 OM_EMU_E147_PORT_BIN=$BIN OM_EMU_E147_PORT_ROM_SHA=$ROM_SHA OM_EMU_E147_PORT_NAND_SHA=$NAND_SHA
[ "$SCPU" = om1 ] && export OM_EMU_E147_SCPU=om1 OM_EMU_SCPU=native
echo "starting $PORT: model E147 with the port container $BIN; sub-CPU: $SCPU"
OM_FW_DIR=/root/fw OM_EMU_MODEL=E147 OM_EMU_PLAY_TOKEN=$TOKEN exec node emu/bin/play.mjs --port "$PORT" \
  --start menu --tab 1,2,1 --debug-api --x-mutant no-host-check --nvram off
