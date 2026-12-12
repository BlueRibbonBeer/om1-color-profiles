#!/bin/bash
rm -f /root/s0/nvram-s1.json; ls -la /root/s0/ | grep -c nvram-s1 || echo "no stage 1 nvram file"
