#!/bin/bash
# stage 0: where the emulator's E147 / E146 unpacked files are (read-only listing)
ls -la /root/om-emu/unpacked/ /root/om-emu/unpacked/E147 /root/om-emu/unpacked/E146 2>&1 | head -40
ls -la /root/fw /root/fw2 2>&1 | head -40
echo "--- sha256 of the E147 main block the emulator uses ---"
sha256sum /root/om-emu/unpacked/E147/*0100.bin 2>/dev/null
