#!/bin/bash
ls -la /root/s0/ | grep -i nvram
ps -eo pid,cmd | grep "play.mjs" | grep -v grep | cut -c1-120 || true
echo "play processes: $(ps -eo cmd | grep -c '[p]lay.mjs')"
