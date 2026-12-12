#!/bin/bash
# stage 0: finish the MN10300 binutils build (only ld is missing). Low priority, 2 jobs: two emulators own the box.
cd /root/binutils-2.43 || exit 1
echo "start $(date +%T)"
nice -n 15 make -j2 all-ld > /tmp/build-ld.log 2>&1
rc=$?
echo "make all-ld exit=$rc  end $(date +%T)"
tail -5 /tmp/build-ld.log
ls -la ld/ld-new 2>&1
