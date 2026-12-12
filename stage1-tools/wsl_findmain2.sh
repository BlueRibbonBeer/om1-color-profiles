#!/bin/bash
cd /root/om-emu/emu
echo "--- nvram in the lab / host ---"
grep -rn "nvram" src/lab/menu.mjs src/lab/play.mjs bin/play.mjs host/*.mjs 2>/dev/null | cut -c1-210 | head -24
echo "--- overlayPatches / readMainFile ---"
grep -n "export function overlayPatches" -A 14 checks/lib/env.mjs | cut -c1-220
