#!/bin/bash
# Launch om-emu for CCWheel-5P (Linux / WSL / macOS).
# Override paths via OM_EMU_DIR, OM_FW_DIR, or OM_MAIN_BIN if needed.
PORT="${1:?usage: $0 <port> <token> <nvram.json> [menu|boot]}"
TOK="${2:?usage: $0 <port> <token> <nvram.json> [menu|boot]}"
NVRAM="${3:?usage: $0 <port> <token> <nvram.json> [menu|boot]}"
START_MODE="${4:-menu}"

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
EMU_DIR="${OM_EMU_DIR:-$REPO_ROOT/emulator/om-emu}"
FW_DIR="${OM_FW_DIR:-$REPO_ROOT/out-fs1}"
MAIN_BIN="${OM_MAIN_BIN:-$FW_DIR/e14p-ccwheel-5p-main.bin}"

cd "$EMU_DIR" || exit 1
if curl -s --noproxy '*' -m 2 "http://127.0.0.1:$PORT/api/status" >/dev/null 2>&1; then
  echo "port $PORT already answers"
  exit 1
fi

EXTRA="--start menu --tab 1,2,1"
if [ "$START_MODE" = "boot" ]; then
  EXTRA=""
fi

MODEL="${OM_EMU_MODEL:-E14P}"
OM_FW_DIR="$FW_DIR" OM_EMU_MODEL="$MODEL" OM_EMU_PLAY_TOKEN="$TOK" \
  exec node emu/bin/play.mjs --port "$PORT" --main "$MAIN_BIN" $EXTRA \
  --debug-api --x-mutant no-host-check --nvram "$NVRAM" --sec-ready
