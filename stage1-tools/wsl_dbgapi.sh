#!/bin/bash
cd /root/om-emu/emu
echo "--- Debugger: probe / hits API ---"
grep -n "  probe(\|  probes(\|  setProbes(\|  hits(\|  probeLog(\|  hitsSince\|probeSink\|  clearProbes" src/debug/debugger.mjs | cut -c1-200 | head -12
sed -n "$(grep -n '  probe(' src/debug/debugger.mjs | head -1 | cut -d: -f1),+12p" src/debug/debugger.mjs | cut -c1-220
echo "--- host/nvram.mjs exports ---"
grep -n "^export" host/nvram.mjs | cut -c1-200
echo "--- play.mjs: main + nvram wiring ---"
grep -n "overlayPatches\|patchedFirmware\|nvram" bin/play.mjs | cut -c1-220 | head -14
