// Dynamic verification for the E146/E14P Color/Mono Profile data-only patch.
// Run with OM_EMU_MODEL=E14P and Node 26:
//   node test_e146_color_profile_data.mjs PATCHED_MAIN OUT_DIR
import fs from 'node:fs';
import path from 'node:path';
import { createHash } from 'node:crypto';

const [mainFile, outDir] = process.argv.slice(2);
if (!mainFile || !outDir) throw new Error('usage: script PATCHED_MAIN OUT_DIR');
const base = '/root/om-emu/emu/';
const { expandImage } = await import(base + 'src/fw/expand.mjs');
const { loadBlock } = await import(base + 'bin/run.mjs');
const { write_outputs } = await import(base + 'checks/lib/png.mjs');
const N = await import(base + 'src/lab/nav.mjs');
const MM = await import(base + 'src/lab/menu.mjs');

const main = new Uint8Array(fs.readFileSync(mainFile));
const env = {
  rom: expandImage(main), resBlock: loadBlock(), createHash,
  writeOutputs: (lab, name, device, comp, dump, dir) => write_outputs(lab, name, device, comp, dump, dir),
};
const AVAILABILITY = 0x603f3d06;
const VALUE_SET = 0x50ab51a1;
const MODES = [54, 55, 56, 57, 58, 59];

fs.mkdirSync(outDir, { recursive: true });
const results = [];

for (const mode of MODES) {
  const dir = path.join(outDir, `mode-${mode}`);
  fs.mkdirSync(dir, { recursive: true });
  const nav = new N.NavSession(env, {
    lang: 'en', device: 'tft', u1: 'skip', start: null, seed: null,
    open_menu: false, out: dir, tag: `mode-${mode}`,
  });
  nav.enter();
  const lab = nav.lab;
  const get = (id) => nav.get(id);
  const setValue = (id, value) => lab.call(VALUE_SET, { d0: id, d1: value, d2: 0 }, null, [0xf0, 0x10], 10000).d0;

  const before = get(111);
  const setRc = setValue(111, mode);
  const after = get(111);
  const av = lab.call(AVAILABILITY, { d0: mode }, null, null, 5000).d0 >>> 0;

  let opened = false, screenshot = null, state = null, error = null;
  try {
    nav.step('OPEN');
    nav.step('OK');
    opened = true;
    state = lab.state_name(lab.state());
    screenshot = nav.screenshot('tft', path.join(dir, 'picture-mode'));
  } catch (e) {
    error = String(e.message);
    try { state = lab.state_name(lab.state()); } catch {}
  }
  results.push({ mode, before, setRc, after, availability: av, opened, state, screenshot, error });
}

fs.writeFileSync(path.join(outDir, 'results.json'), JSON.stringify(results, null, 2));
console.log(JSON.stringify(results, null, 2));
process.exitCode = results.every((r) => r.setRc === 0 && r.after === r.mode && r.availability === 865 && r.opened) ? 0 : 1;
