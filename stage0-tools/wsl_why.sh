#!/bin/bash
# why did the play instances stop: the tail of their session logs
for m in E14P E147; do
  echo "===== $m sessions ====="
  ls -la --time-style=full-iso /root/om-emu/emu/out/play/$m/ 2>/dev/null | tail -5
  last=$(ls -d /root/om-emu/emu/out/play/$M*/ 2>/dev/null | tail -1)
  last=$(ls -d /root/om-emu/emu/out/play/$m/*/ 2>/dev/null | tail -1)
  echo "last: $last"; ls -la --time-style=full-iso "$last" 2>/dev/null | head -12
  f="$last/session.json"
  [ -f "$f" ] && { echo "--- session.json size $(stat -c %s "$f") ; tail -c 1500 ---"; tail -c 1500 "$f"; echo; }
done
echo "===== shell histories / who ====="
who; last -n 8 2>/dev/null | head -8
echo "===== processes on the pts of the old sessions ====="
ps -eo pid,ppid,sid,tty,lstart,cmd | grep -E "pts/(21|13)|play.mjs" | grep -v grep | cut -c1-160
