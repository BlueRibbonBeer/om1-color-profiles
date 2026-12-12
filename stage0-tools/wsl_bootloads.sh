#!/bin/bash
cp /mnt/c/Users/Administrator/Desktop/OMS/stage0-tools/bootloads.mjs /root/s0/bootloads.mjs
cd /root/s0
export PATH="/root/node-v26.11.1-linux-x64/bin:$PATH"
nice -n 10 node bootloads.mjs e146 e146cp2 e147 2>&1
