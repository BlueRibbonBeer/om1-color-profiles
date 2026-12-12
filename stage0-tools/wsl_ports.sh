#!/bin/bash
ss -ltnp 2>/dev/null | grep -E ":(89[0-9][0-9]|189[0-9][0-9]) " | awk '{print $4, $6}'
echo "--- node processes ---"
ps -eo pid,lstart,cmd | grep -E "[n]ode " | cut -c1-170
