#!/bin/bash
# print the parts of om-emu that decide which firmware files a run loads
cd /root/om-emu/emu
echo "===== host/firmware.mjs ($(wc -l < host/firmware.mjs) lines)"; cat host/firmware.mjs
echo "===== src/fw/model.mjs ($(wc -l < src/fw/model.mjs) lines), MODEL_INFO / model selection"; grep -n "MODEL_INFO\|export\|MODEL =" src/fw/model.mjs | head -40
