#!/bin/bash
# dis.sh <start-hex> <end-hex> [main-block] : objdump a range of the decoded main block (independent of the big listing)
S=$1; E=$2; F=${3:-/root/fw/e14p-base-main.bin}
B=0x60021020
/root/mn10300-objdump -D -b binary -m mn10300 -EL --adjust-vma=$B --start-address=$((0x$S)) --stop-address=$((0x$E)) $F | tail -n +8 | sed -e 's/\t/ /g' -e 's/  */ /g'
