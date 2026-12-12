#!/bin/bash
# Insert (or remove) the env-gated "E147-on-E143 port" override in om-emu's models.mjs, then show the result.
#   MSYS_NO_PATHCONV=1 wsl -u root -- bash /mnt/c/Users/Administrator/Desktop/OMS/e147port-tools/wsl_emu_override.sh [--remove]
T=/mnt/c/Users/Administrator/Desktop/OMS/e147port-tools
python3 $T/emu_port_override.py "$@"
echo "--- the block in models.mjs:"
grep -n -A11 "e147port: the E147-on-E143 port" /root/om-emu/emu/src/fw/models.mjs | cut -c1-150
echo "--- syntax check:"
cd /root/om-emu/emu && /root/node-v26.11.1-linux-x64/bin/node --check src/fw/models.mjs && echo "models.mjs parses"
echo "--- E147 as a stock run sees it:"
/root/node-v26.11.1-linux-x64/bin/node -e 'import("/root/om-emu/emu/src/fw/models.mjs").then(m=>console.log("   bin", m.MODELS.E147.bin, "| sound", JSON.stringify(m.MODELS.E147.res_nand.sound), "| rom_sha256", m.MODELS.E147.rom_sha256.slice(0,12)))'
echo "--- E147 as a port run sees it (needs /root/p3/e147port-model.env from mkunpack.mjs):"
if [ -f /root/p3/e147port-model.env ]; then
  set -a; . /root/p3/e147port-model.env; set +a
  OM_EMU_E147_PORT=1 OM_EMU_E147_PORT_BIN=$BIN OM_EMU_E147_PORT_ROM_SHA=$ROM_SHA OM_EMU_E147_PORT_NAND_SHA=$NAND_SHA \
  /root/node-v26.11.1-linux-x64/bin/node -e 'import("/root/om-emu/emu/src/fw/models.mjs").then(m=>console.log("   bin", m.MODELS.E147.bin, "| sound", JSON.stringify(m.MODELS.E147.res_nand.sound), "| rom_sha256", m.MODELS.E147.rom_sha256.slice(0,12), "| as E14P:", JSON.stringify(m.MODELS.E14P.res_nand.sound) === JSON.stringify(m.MODELS.E147.res_nand.sound)))'
else echo "   (no env file yet)"; fi
