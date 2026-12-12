# Emulator Notes & Local Patches

- `emulator/om-emu/` is a clean copy of upstream [`flatpanda/om-emu`](https://github.com/flatpanda/om-emu) at commit `88e6502` (with `.git/`, `fw/`, `unpacked/`, `out/`, and `node_modules/` excluded).
- `om-emu-e14p-e147port.patch` (198 lines, generated against upstream commit `24f2866`) records our local modifications used during testing in WSL:
  - `emu/host/server.mjs`: log full error stack traces to `stderr` on HTTP server error
  - `emu/src/fw/models.mjs`: `E14P` (`OM-1` running `E146` 1.3-port-fs1) model definition, plus optional `OM_EMU_E147_SOUND` / `OM_EMU_E147_PORT` / `OM_EMU_E147_SCPU` overrides for E147-on-E143 testing
  - `emu/src/fw/ports.mjs`: `PORTS.E14P`, `FACTS.E14P`, `KNOBS.E14P` aliases pointing to `E146`
