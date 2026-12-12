#!/bin/bash
echo "=== all call sites of the array-view builder 0x6118b93e ==="
grep -n "6118b93e" /tmp/fix8.dis | grep -v "^.*6118b93e:" | cut -c1-90
