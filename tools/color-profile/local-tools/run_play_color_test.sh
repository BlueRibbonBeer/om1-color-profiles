#!/bin/bash
set -euo pipefail
NODE=/root/node-v26.11.1-linux-x64/bin/node
EMU=/root/om-emu
MAIN=/mnt/c/Users/Administrator/Desktop/OMS/out-color-profiles/e14p-color-profiles-data-test-main.bin
OUT=/mnt/c/Users/Administrator/Desktop/OMS/out-color-profiles/play-test
PORT=8904
TOKEN=e14ptest8904
mkdir -p "$OUT"
rm -f "$OUT"/*.png "$OUT"/*.json "$OUT"/*.log
cd "$EMU"
OM_FW_DIR=/root/fw2 OM_EMU_MODEL=E14P OM_EMU_PLAY_TOKEN=$TOKEN \
  "$NODE" emu/bin/play.mjs --port $PORT --main "$MAIN" --nvram off --start menu --tab 1,1,3 --debug-api --x-mutant no-host-check \
  > "$OUT/server.log" 2>&1 &
PID=$!
trap 'kill $PID 2>/dev/null || true' EXIT
sleep 20
U=http://127.0.0.1:$PORT
H=(-H "x-token: $TOKEN")
api() { curl -s --noproxy '*' -m 20 "${H[@]}" "$@"; }
post() { api -X POST -H 'Content-Type: application/json' -d "$1" "$U/api/input"; }
key() {
  post "{\"type\":\"key\",\"id\":\"$1\",\"action\":\"down\"}" >/dev/null
  sleep 0.2
  post "{\"type\":\"key\",\"id\":\"$1\",\"action\":\"up\"}" >/dev/null
  sleep 1
}
frame() {
  api "$U/api/frame?after=0" -o "$OUT/$1.png"
  api "$U/api/status?after=0" > "$OUT/$1-status.json"
}
frame 00-menu
key ok
frame 01-carousel
for n in $(seq 1 12); do
  post "{\"type\":\"dial\",\"id\":\"sub\",\"detents\":1}" >/dev/null
  sleep 1
  frame "$(printf '03-dial-%02d' "$n")"
done
api "$U/api/log" > "$OUT/input-log.json"
api "$U/api/status?after=0" > "$OUT/final-status.json"
echo "frames: $(find "$OUT" -name '*.png' | wc -l)"
python3 - <<'PY'
import json
p='/mnt/c/Users/Administrator/Desktop/OMS/out-color-profiles/play-test/final-status.json'
d=json.load(open(p))
print('phase:',d.get('phase'),'screen:',d.get('screen'),'frame_seq:',d.get('frame_seq'))
print('last:',d.get('last'))
PY
