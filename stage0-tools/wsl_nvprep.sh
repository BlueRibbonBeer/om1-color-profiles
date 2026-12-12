#!/bin/bash
rm -f /root/s0/nvram-q5.json /root/s0/nvram-q5.json.*
ls -la /root/s0/ | grep -i nvram || echo "no q5 nvram file yet"
