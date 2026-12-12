#!/bin/bash
# stage 0: the E143 dump (not done by the first pass), then the three instruction tables
bash /mnt/c/Users/Administrator/Desktop/OMS/stage0-tools/s0_setup.sh dump
cd /root/s0
for i in e146 e147 e143; do
  [ -f $i.tbl ] && continue
  nice -n 15 python3 -I /mnt/c/Users/Administrator/Desktop/OMS/stage0-tools/fwtokenize.py dis-$i.txt $i.tbl.part && mv $i.tbl.part $i.tbl
done
ls -la /root/s0/*.tbl; free -m | sed -n 2p
# the tables for the Windows side: hard links in a directory the Windows user can traverse (/root is 0700)
mkdir -p /tmp/s0pub && chmod 755 /tmp/s0pub
for i in e146 e147 e143; do [ -f /root/s0/$i.tbl ] && ln -f /root/s0/$i.tbl /tmp/s0pub/$i.tbl && chmod 644 /tmp/s0pub/$i.tbl; done
ls -la /tmp/s0pub
