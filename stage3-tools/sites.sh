#!/bin/bash
for ln in 25397 25422 25436 25452 25489 25555 25563 25584 25605 25630 28728; do
  echo "== line $ln =="
  sed -n "${ln},$((ln+7))p" /tmp/fix6.dis
done
