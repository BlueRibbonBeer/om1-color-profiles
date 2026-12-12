#!/bin/bash
# one headless session (about 1 GB): no other emulator instance may be running
if ps -eo cmd | grep -q '[p]lay.mjs'; then echo "a play instance is running: not starting (WSL has a 4 GB cap)"; exit 1; fi
cp /mnt/c/Users/Administrator/Desktop/OMS/stage0-tools/bootwatch.mjs /root/s0/bootwatch.mjs
cd /root/s0 && mkdir -p /tmp/s0bw
export PATH="/root/node-v26.11.1-linux-x64/bin:$PATH"
OM_FW_DIR=/root/fw OM_EMU_MODEL=E14P nice -n 10 node bootwatch.mjs 2>&1 | tail -32
free -m | sed -n 2p
