#!/bin/bash
set -euo pipefail
NODE=/root/node-v26.11.1-linux-x64/bin/node
EMU=/root/om-emu
MAIN=/mnt/c/Users/Administrator/Desktop/OMS/out-color-profiles/e14p-color-profiles-data-test-main.bin
OUT=/mnt/c/Users/Administrator/Desktop/OMS/out-color-profiles/scp-test
PORT=8904
TOKEN=e14pscp8904
mkdir -p "$OUT"; rm -f "$OUT"/*
cd "$EMU"
OM_FW_DIR=/root/fw2 OM_EMU_MODEL=E14P OM_EMU_PLAY_TOKEN=$TOKEN \
  "$NODE" emu/bin/play.mjs --port $PORT --main "$MAIN" --nvram off --start shooting \
  --debug-api --x-mutant no-host-check > "$OUT/server.log" 2>&1 &
PID=$!; trap 'kill $PID 2>/dev/null || true' EXIT
sleep 20
U=http://127.0.0.1:$PORT; H=(-H "x-token: $TOKEN")
api(){ curl -s --noproxy '*' -m 20 "${H[@]}" "$@"; }
post(){ api -X POST -H 'Content-Type: application/json' -d "$1" "$U/api/input" >/dev/null; }
key(){ post "{\"type\":\"key\",\"id\":\"$1\",\"action\":\"down\"}"; sleep .2; post "{\"type\":\"key\",\"id\":\"$1\",\"action\":\"up\"}"; sleep 1; }
frame(){ api "$U/api/frame?after=0" -o "$OUT/$1.png"; api "$U/api/status?after=0" > "$OUT/$1-status.json"; }
frame 00-shooting
key ok
frame 01-scp
api "$U/api/log" > "$OUT/input-log.json"
