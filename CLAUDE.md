# Claude / Coding Agent Project Guide

Read and strictly follow [`AGENTS.md`](./AGENTS.md).

**Key rule to save user tokens:**
- Routine firmware patching ONLY uses `python patch_firmware.py <input.BIN>`.
- **Never** launch `emulator/om-emu/` (`play.mjs`, `wsl_play_5p.sh`) or run `verify_ccwheel_5p.py` / `verify_ccwheel_b.py` after `patch_firmware.py` finishes, unless the user **explicitly requests emulator testing** or you modified `.s`/`.ld` assembly files.
