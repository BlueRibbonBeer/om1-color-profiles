#!/bin/bash
cd /root/om-emu/emu
grep -rn "'--main'\|\"--main\"\|mainArg\|opts.main\|o.main\b" --include=*.mjs bin/play.mjs src/host src/lab/play.mjs src/lab/player.mjs 2>/dev/null | cut -c1-200 | head -14
echo "---"
grep -n "export function patchedFirmware" -B2 -A8 checks/lib/env.mjs | cut -c1-220
echo "--- how --nvram FILE reaches the lab ---"
grep -rn "nvram" src/lab/play.mjs | cut -c1-200 | head -10
