# Claude / Coding Agent Project Guide

Read and strictly follow [`AGENTS.md`](./AGENTS.md).

**Key rule to save user tokens:**
- Routine firmware patching ONLY uses `python patch_firmware.py <input.BIN>` (CCWheel-5P + Crop Modes; `--no-crop` / `--no-ccwheel` select a single module).
- **Never** launch `emulator/om-emu/` (`play.mjs`, `wsl_play_5p.sh`) or run `verify_ccwheel_5p.py` / `verify_crop_modes.py` after `patch_firmware.py` finishes, unless the user **explicitly requests emulator testing** or you modified `.s`/`.ld` assembly files.
- Crop Modes is verified in `om-emu` only; say so when reporting, and do not present it as camera-tested.
