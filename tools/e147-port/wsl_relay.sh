#!/bin/bash
# The browser relay for the E147-on-E143 port instance: 18906 -> 8906 (HTTP header rewrite).
# Run as its own background task (it dies with the session that started it):
#   MSYS_NO_PATHCONV=1 wsl -u root -- bash /mnt/c/Users/Administrator/Desktop/OMS/e147port-tools/wsl_relay.sh
export PATH="/root/node-v26.11.1-linux-x64/bin:$PATH"
if ss -ltn 2>/dev/null | grep -q ':18906 '; then echo "18906 is already relayed: not starting another"; exit 1; fi
mkdir -p /root/p3 && cp /mnt/c/Users/Administrator/Desktop/OMS/e147port-tools/relay.mjs /root/p3/relay-e147port.mjs
cd /root/p3 && exec node relay-e147port.mjs
