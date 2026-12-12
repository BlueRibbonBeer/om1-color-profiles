#!/bin/bash
# E147->E143 port work area in WSL's ext4: read-only copies of the decoded main blocks and block 3s.
# usage (Windows side): MSYS_NO_PATHCONV=1 wsl -u root -- bash /mnt/c/Users/Administrator/Desktop/OMS/e147port-tools/wsl_setup.sh
S=/root/p3
mkdir -p $S
OMS=/mnt/c/Users/Administrator/Desktop/OMS/e147port-out/blk
for t in port e146 e147 e143 oldport; do
  cp -f $OMS/${t}_blk0.bin $S/$t.bin
  cp -f $OMS/${t}_blk3.bin $S/${t}_blk3.bin
done
chmod -R a+rX $S
sha256sum $S/*.bin | cut -c1-16,65-
