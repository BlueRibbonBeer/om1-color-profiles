#!/bin/bash
# Unpack the E147-on-E143 port container for om-emu (mkunpack.mjs) and refresh the override in models.mjs.
#   MSYS_NO_PATHCONV=1 wsl -u root -- bash /mnt/c/Users/Administrator/Desktop/OMS/e147port-tools/wsl_unpack.sh [CONTAINER (in /mnt/c/...)]
# default container: OMS/e147port-out/build/E1431900-OM3PORT.BIN. The unpacked files go to /root/om-emu/unpacked/E14Q/
# (the code comes from the container's heads unless given), the digests to /root/p3/e147port-model.env.
T=/mnt/c/Users/Administrator/Desktop/OMS/e147port-tools
BIN=${1:-/mnt/c/Users/Administrator/Desktop/OMS/e147port-out/build/E1431900-OM3PORT.BIN}
cd /root/om-emu/emu || exit 1
sha256sum "$BIN" | cut -c1-64
/root/node-v26.11.1-linux-x64/bin/node $T/mkunpack.mjs "$BIN" 14Q || exit 1
ls -la /root/om-emu/unpacked/E14Q/
bash $T/wsl_emu_override.sh
