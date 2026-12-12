#!/bin/bash
# the browser relays for the color-wheel pair: 18903 -> 8903 and 18905 -> 8905 (HTTP header rewrite).
# Run as its own background task (it dies with the session that started it).
export PATH="/root/node-v26.11.1-linux-x64/bin:$PATH"
if ss -ltn 2>/dev/null | grep -q ':18903 '; then echo "18903 is already relayed: not starting another"; exit 1; fi
cp /mnt/c/Users/Administrator/Desktop/OMS/stage0-tools/relay-cp.mjs /root/s0/relay-cp.mjs
cd /root/s0 && exec node relay-cp.mjs
