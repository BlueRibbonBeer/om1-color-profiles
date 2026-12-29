# Claude / Coding Agent Project Guide

Read and strictly follow [`AGENTS.md`](./AGENTS.md).

**Key rules:**
- Routine firmware patching ONLY uses `python patch_firmware.py <input.BIN>` (default: `CCWheel-5P + Crop Modes + Half-Frame Diptych`; use `--no-diptych` / `--no-crop` / `--no-ccwheel` to toggle individual modules).
- **Never** launch `emulator/om-emu/` (`play.mjs`, `wsl_play_5p.sh`) or run `verify_ccwheel_5p.py` / `verify_crop_modes.py` after `patch_firmware.py` finishes, unless the user **explicitly requests emulator testing** or you modified `.s`/`.inc`/`.ld` assembly files.
- Report camera-verification status accurately (emulator results are not camera results): on `E14P`, Diptych v5.7 core and Crop Modes boot/frame-lines/rear-LCD AF cursor are camera-verified, whereas Crop Modes capture/histogram/playback/magnify and `E143 v1.9` / v5.8 3-in-1 combined builds are not yet camera-tested.
