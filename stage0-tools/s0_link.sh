#!/bin/bash
# the instruction tables for the Windows side: hard links in a directory the Windows user can traverse and that
# survives WSL restarts (/root is 0700; /tmp is wiped when the VM restarts or cleaned while it runs)
mkdir -p /srv/s0 && chmod 755 /srv/s0 /srv
for i in e146 e147 e143; do [ -f /root/s0/$i.tbl ] && ln -f /root/s0/$i.tbl /srv/s0/$i.tbl && chmod 644 /srv/s0/$i.tbl; done
mkdir -p /tmp/s0pub && chmod 755 /tmp/s0pub
for i in e146 e147 e143; do [ -f /root/s0/$i.tbl ] && ln -f /root/s0/$i.tbl /tmp/s0pub/$i.tbl; done
ls -la /srv/s0
