#!/bin/bash
export PATH="/root/node-v26.11.1-linux-x64/bin:$PATH"
cd /root/om-emu/emu || exit 1
mkdir -p /root/dis
node /mnt/c/Users/Administrator/Desktop/OMS/stage3-tools/names.mjs "$1" "$2" 2>&1 | tail -8
