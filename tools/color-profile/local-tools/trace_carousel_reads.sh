#!/bin/bash
set -euo pipefail
NODE=/root/node-v26.11.1-linux-x64/bin/node
EMU=/root/om-emu
MAIN=/mnt/c/Users/Administrator/Desktop/OMS/out-color-profiles/e14p-color-profiles-data-test-main.bin
OUT=/mnt/c/Users/Administrator/Desktop/OMS/out-color-profiles
PORT=8905
TOKEN=trace8905
cd "$EMU"
OM_FW_DIR=/root/fw2 OM_EMU_MODEL=E14P OM_EMU_PLAY_TOKEN=$TOKEN \
  "$NODE" emu/bin/play.mjs --port $PORT --main "$MAIN" --nvram off --start shooting \
  --debug-api --x-mutant no-host-check > /tmp/trace-carousel-server.log 2>&1 &
PID=$!; trap 'kill $PID 2>/dev/null || true' EXIT
sleep 20
U=http://127.0.0.1:$PORT; H=(-H "x-token: $TOKEN")
api(){ curl -s --noproxy '*' -m 20 "${H[@]}" "$@"; }
post(){ api -X POST -H 'Content-Type: application/json' -d "$1" "$U/api/input" >/dev/null; }
key(){ post "{\"type\":\"key\",\"id\":\"$1\",\"action\":\"down\"}"; sleep .2; post "{\"type\":\"key\",\"id\":\"$1\",\"action\":\"up\"}"; sleep 1; }
dbg(){ api -H 'Content-Type: application/json' -d "$1" "$U/api/debug"; }

dbg '{"op":"probe","mem":[
 {"addr":"0x61506c28","len":800,"kind":"r"},
 {"addr":"0x605ecaa8","len":920,"kind":"r"},
 {"addr":"0x605e7010","len":160,"kind":"r"},
 {"addr":"0x605efca8","len":188,"kind":"r"},
 {"addr":"0x615765f4","len":536,"kind":"r"},
 {"addr":"0x605f01cc","len":584,"kind":"r"},
 {"addr":"0x605cebfc","len":424,"kind":"r"},
 {"addr":"0x605ece40","len":472,"kind":"r"}
]}' > /tmp/watch.json
key ok
key ok
post '{"type":"dial","id":"sub","detents":1}'
sleep 2
dbg '{"op":"hits","limit":2000}' > "$OUT/carousel-read-hits.json"
api "$U/api/status?after=0" > "$OUT/carousel-trace-status.json"
api "$U/api/frame?after=0" -o "$OUT/carousel-trace-frame.png"
python3 - <<'PY'
import json, collections
p='/mnt/c/Users/Administrator/Desktop/OMS/out-color-profiles/carousel-read-hits.json'
d=json.load(open(p)); hits=d.get('hits',[])
print('hits',len(hits),'dropped',d.get('dropped'))
c=collections.Counter(h.get('range') for h in hits)
print('ranges',dict(c))
for h in hits[:120]: print(h.get('range'),h.get('dir'),h.get('size'),h.get('addr'),h.get('pc'))
PY
