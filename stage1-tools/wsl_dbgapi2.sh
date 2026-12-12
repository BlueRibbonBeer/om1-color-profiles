#!/bin/bash
cd /root/om-emu/emu
sed -n 210,240p src/debug/debugger.mjs | cut -c1-260
echo "--- host/nvram.mjs fileNvram ---"
sed -n 1,40p host/nvram.mjs | cut -c1-200
