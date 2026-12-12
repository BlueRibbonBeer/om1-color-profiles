#!/usr/bin/env python3
"""Let om-emu's E147 model run the E147-on-E143 port container.

    python3 emu_port_override.py [--emu /root/om-emu] [--remove]

The lab ties a model to fixed facts (PITFALLS.md #19). Two of E147's do not fit the ported main block:
its sound area (index, guard range) is at 0x4e3e0000..0x4e420000, where the port keeps the OM-1's
0x4e420000..0x4e460000; and its digests pin the stock file. A new model code would lose the E147-specific
lab code keyed on the literal 'E147' (src/lab/play.mjs, playui.mjs, rec.mjs, camapp.mjs ...), as E14P
shows (it is known to models.mjs and ports.mjs only). So one env-gated block goes at the end of
models.mjs: when OM_EMU_E147_PORT=1 it gives E147 the port's sound facts and the file name and digests
of an unpacked port container (mkunpack.mjs writes them; wsl_play_start.sh passes them on); every other
run is untouched. A backup is kept next to the file; --remove undoes.
Run inside WSL (the file lives in WSL's ext4).
"""
import argparse
import shutil
import sys
from pathlib import Path

MARK = '// e147port: the E147-on-E143 port (OMS/e147port-tools/emu_port_override.py)'
BLOCK = MARK + """
// The E147-on-E143 port (OMS/e147port-tools/build_e147port.py) keeps the sound area where the OM-1 has it,
// 0x4e420000..0x4e460000 (OM-1 v1.9's and E14P's facts), as the reference E146->E143 port does, and runs
// from a container of its own. Only a run that sets OM_EMU_E147_PORT=1 gets these; the stock E147 model
// is unchanged. The variables come from mkunpack.mjs by way of wsl_play_start.sh.
// With OM_EMU_E147_SCPU=om1 the sub-CPU is the OM-1's image, run in low-level emulation as E14P runs it
// (E147 itself has no scpu_lle: its sub-CPU is scripted), which is what the port container carries.
if (globalThis.process?.env?.OM_EMU_E147_PORT === '1' && MODELS.E147?.res_nand?.sound) {
  const env = globalThis.process.env;
  MODELS.E147 = { ...MODELS.E147, bin: env.OM_EMU_E147_PORT_BIN, rom_sha256: env.OM_EMU_E147_PORT_ROM_SHA,
    res_nand: { ...MODELS.E147.res_nand, extract_sha256: env.OM_EMU_E147_PORT_NAND_SHA,
      sound: { ...MODELS.E147.res_nand.sound, load: 0x4e420000, guard: [0x4e420000, 0x4e460000] } } };
  if (env.OM_EMU_E147_SCPU === 'om1' && MODELS.E14P?.scpu_lle) MODELS.E147.scpu_lle = MODELS.E14P.scpu_lle;
}
"""
ANCHOR = 'export const codeOf = '


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--emu', default='/root/om-emu')
    ap.add_argument('--remove', action='store_true')
    a = ap.parse_args()
    path = Path(a.emu) / 'emu/src/fw/models.mjs'
    src = path.read_text(encoding='utf-8')
    if MARK in src:
        i = src.index(MARK)
        j = src.index('\n}\n', i) + 3
        src = src[:i] + src[j:].lstrip('\n')
        print('removed the earlier override block')
    if a.remove:
        path.write_text(src, encoding='utf-8')
        print('removed the override from', path)
        return
    if ANCHOR not in src:
        raise SystemExit(f'{path}: anchor line not found (a different om-emu version?)')
    bak = path.with_name('models.mjs.pre-e147port')
    if not bak.exists():
        shutil.copy2(path, bak)
        print('backup written:', bak)
    k = src.index(ANCHOR)
    head, tail = src[:k], src[k:]
    nl = head.rindex('\n')
    head = head[:nl + 1] + BLOCK + '\n' + head[nl + 1:]
    path.write_text(head + tail, encoding='utf-8')
    print('inserted the env-gated override in', path, f'({len(BLOCK.splitlines())} lines)')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
