# Agent Instructions for `om1-color-profiles`

## Critical Rule: Do NOT Launch the Emulator for Routine Firmware Builds

**STOP immediately after running `python patch_firmware.py <input.BIN>` unless the user explicitly asked for emulator testing OR you edited `.s` / `.inc` / `.ld` assembly source code.**

1. **Standard workflow (Users & AI Agents)**:
   - Run `python patch_firmware.py <path/to/firmware.BIN>` (pure Python stdlib — no WSL, no compiler, no Node.js).
   - `patch_firmware.py` **already validates everything needed** for a flashable image:
     - `OE\x14\x30` container header & Block 0 geometry / integrity checksum
     - Lineage detection (`e14p` vs `e143`) and stock code anchor verification
     - Exact hook bytes, zero unmapped PM refs, Section 1/2/6 cave bounds & ELF relocation across all enabled modules (`CCWheel-5P`, `Crop Modes`, `Half-Frame Diptych`)
     - Output container checksum (`tail cks`), Block 0 self-consistency check, and (when Diptych is enabled) `DIPTYCH/DIPTA53.DAT` readback SHA-256 verification
   - **Once `patch_firmware.py` exits with code 0 and prints `[done] Build & static self-checks passed`, STOP and return**:
     - The generated `DCOLYMP/E1439999.BIN` path and SHA-256
     - The `DIPTYCH/DIPTA53.DAT` path and SHA-256 (when Diptych is enabled)
     - The `Enabled modules` line
     - Accurate camera-verification caveats:
       - When Crop Modes is included: boot, frame lines, and rear-LCD joystick/AF box are camera-verified on `E14P`, while photo crop, live-view crop, histogram, playback, magnify, and `E143` capture remain unverified on a real camera.
       - When Diptych is included: the `E14P` v5.7 core engine is camera-verified, while `E143 v1.9` and v5.8 3-in-1 combined builds are verified in unit tests and `om-emu` only (not yet camera-tested).

2. **Forbidden unless explicitly requested**:
   - **DO NOT** start `emulator/om-emu/`, `emu/bin/play.mjs`, `wsl_play_5p.sh`, or any Node.js server just to "double check" a `patch_firmware.py` build.
   - **DO NOT** run `tests/verify_ccwheel_5p.py`, `tests/verify_crop_modes.py` or any `om-emu` UI automation unprompted — running the emulator consumes large amounts of time and tokens for zero benefit on standard firmware builds.

3. **When emulator use IS appropriate (Advanced / Developers only)**:
   - The user explicitly asks to test in `om-emu`, OR
   - You modified `.s` assembly / `.inc` / `.ld` linker scripts / C3D hooks (any module) and need live behavior verification before publishing.
   - For manual/advanced instructions, see [`README.md`](./README.md) Section 5 (Developer Guide) and [`emulator/patches/README.md`](./emulator/patches/README.md).
   - Emulator results are not camera results: report them as emulator results and list what was not exercised.

4. **Modules and switches**:
   - `patch_firmware.py` injects `CCWheel-5P`, `Crop Modes`, and `Half-Frame Diptych` (`3:4×2`, A53 v5.8) together by default, and copies `DIPTYCH/DIPTA53.DAT` into `to-card-*/DIPTYCH/`. Use `--no-diptych` to get legacy `*-ccwheel-5p-crop` output names; `--no-crop` and `--no-ccwheel` toggle the other two modules.
   - After editing `.s` / `.inc` / `.ld` files, re-run the corresponding `asm_*.sh all` script (`asm_ccwheel_5p.sh`, `asm_crop_modes.sh`, `asm_diptych.sh`) so `prebuilt*.json` match the sources; end users build from those prebuilt files alone.
   - On derived firmwares that already carry another mod's hooks (e.g. Q-LUT on `E1439999.BIN`), the string hook is **chained** to the existing one and the icon lookup restores the facade's `d1` contract before jumping back to stock — third-party hooks must never be blind-replaced; all patch sites are stock-byte-verified at build time and the build aborts on any mismatch. Full post-mortem: [`docs/CROP_MODES_PITFALLS.md`](./docs/CROP_MODES_PITFALLS.md).
