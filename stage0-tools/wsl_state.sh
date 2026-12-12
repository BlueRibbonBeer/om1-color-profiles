#!/bin/bash
date '+%F %T'; free -m | sed -n 2p
ps -eo pid,lstart,cmd | grep -E "play.mjs|objdump|tokenize" | grep -v grep | cut -c1-150
ls -la /tmp/s0pub/ 2>/dev/null | tail -4
