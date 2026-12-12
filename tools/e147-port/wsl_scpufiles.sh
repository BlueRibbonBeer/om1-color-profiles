#!/bin/bash
cd /root/om-emu/emu
echo "--- SCPU image files in unpacked/:"; find /root/om-emu/unpacked -name '*0107*' -o -name '*scpu*' | head -20
echo "--- who sets / reads scpuImage:"; grep -rn "scpuImage\|scpuPath\|scpu_lle" host bin checks/lib src/fw/model.mjs src/lab/play.mjs 2>/dev/null | cut -c1-240 | head -30
echo "--- memory:"; free -m | sed -n 2p
