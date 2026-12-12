#!/bin/bash
# restart.sh <port> <token> <main-block-name> : stop any play instance on <port>, stage the block, start a new instance
PORT=$1; TOK=$2; MAIN=$3
pkill -f "por[t] $PORT" 2>/dev/null; sleep 2
cp /mnt/c/Users/Administrator/Desktop/OMS/out-fs1/$MAIN /root/fw/$MAIN || exit 1
echo "staged $MAIN sha256 $(sha256sum /root/fw/$MAIN | cut -c1-16)"
exec bash /mnt/c/Users/Administrator/Desktop/OMS/stage1-tools/wsl_play.sh $PORT $TOK $MAIN
