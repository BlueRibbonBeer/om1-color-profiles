# Emulator Notes & Local Patches

- `emulator/om-emu/` is a complete runnable copy of upstream [`flatpanda/om-emu`](https://github.com/flatpanda/om-emu) at commit `88e6502` (with `.git/`, `fw/`, `unpacked/`, `out/`, `emu/out/`, and `node_modules/` excluded) **with `om-emu-e14p-e147port.patch` already pre-applied** — no manual patching is needed before running `play.mjs` for `E143` or `E14P`.
- `om-emu-e14p-e147port.patch` (generated against upstream `88e6502`) documents the local additions pre-applied in `emulator/om-emu/`:
  - `emu/host/server.mjs`: log full error stack traces to `stderr` on HTTP server error
  - `emu/src/fw/models.mjs`: `MODELS.E14P` (`OM-1` running `E146` 1.3-port-fs1, `OM1-2-PORT-VERSION.BIN` base `9c43cf0ff5ef7a97...` + `E143` `0x4e420000..0x4e460000` sound NAND window), plus optional `OM_EMU_E147_SOUND` / `OM_EMU_E147_PORT` / `OM_EMU_E147_SCPU` overrides
  - `emu/src/fw/ports.mjs`: `PORTS.E14P`, `FACTS.E14P`, `KNOBS.E14P` aliases pointing to `E146`

> Regular users and AI Agents building firmware with `patch_firmware.py` **do NOT need to run `emulator/om-emu/`**. See [`AGENTS.md`](../../AGENTS.md).
