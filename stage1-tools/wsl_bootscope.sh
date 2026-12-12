#!/bin/bash
# one headless session (about 1 GB): at most one other emulator instance may be running
export PATH="/root/node-v26.11.1-linux-x64/bin:$PATH"
export OM_EMU_MODEL=E14P
n=$(ps -eo cmd | grep -c '[p]lay.mjs'); echo "running play instances: $n"
cp /mnt/c/Users/Administrator/Desktop/OMS/stage1-tools/bootscope.mjs /root/s0/bootscope.mjs
cp /root/s0/nvram-s1b.json /root/s0/nvram-s1b-scope.json
mkdir -p /tmp/s1bs
cd /root/s0
echo "===== 1. blank camera ====="
MAIN=/root/fw/e14p-cp3a-main.bin nice -n 10 node bootscope.mjs 2>&1 | tail -30
echo "===== 2. settings file written by cp2 with picture mode 55 (Color Profile 2), sectors 0 ====="
MAIN=/root/fw/e14p-cp3a-main.bin NV=/root/s0/nvram-s1b-scope.json nice -n 10 node bootscope.mjs 2>&1 | tail -30
free -m | sed -n 2p
