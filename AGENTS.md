# Agent Instructions for `om1-color-profiles`

## Critical Rule: Do NOT Launch the Emulator for Routine Firmware Builds

**STOP immediately after running `python patch_firmware.py <input.BIN>` unless the user explicitly asked for emulator testing OR you edited `.s` / `.ld` assembly source code.**

1. **Standard workflow (Users & AI Agents)**:
   - Run `python patch_firmware.py <path/to/firmware.BIN>` (pure Python stdlib — no WSL, no compiler, no Node.js).
   - `patch_firmware.py` **already validates everything needed** for a flashable image:
     - `OE\x14\x30` container header & Block 0 geometry / integrity checksum
     - Lineage detection (`e14p` vs `e143`) and stock code anchor verification
     - Exact hook bytes, zero unmapped PM refs, Section 1/2 cave bounds & ELF relocation
     - Output container checksum (`tail cks`) and SHA-256 reference match (or self-consistency check for derived mods)
   - **Once `patch_firmware.py` exits with code 0 and prints `[done] Build & static self-checks passed`, STOP and return the generated `DCOLYMP/E1439999.BIN` path and SHA-256 to the user.**

2. **Forbidden unless explicitly requested**:
   - **DO NOT** start `emulator/om-emu/`, `emu/bin/play.mjs`, `wsl_play_5p.sh`, or any Node.js server just to "double check" a `patch_firmware.py` build.
   - **DO NOT** run `stage3-tools/ccwheel-5p/verify_ccwheel_5p.py`, `verify_ccwheel_b.py`, or any `om-emu` UI automation unprompted — running the emulator consumes large amounts of time and tokens for zero benefit on standard firmware builds.

3. **When emulator use IS appropriate (Advanced / Developers only)**:
   - The user explicitly asks to test in `om-emu`, OR
   - You modified `.s` assembly / `.ld` linker scripts / C3D hooks and need live behavior verification before publishing.
   - For manual/advanced instructions, see [`README.md`](./README.md) §2.3 and [`emulator/patches/README.md`](./emulator/patches/README.md).
