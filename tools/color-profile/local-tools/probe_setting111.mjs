// Probe setting 111 through the native value->raw mapper and raw GUI setter.
const base = '/root/om-emu/emu/';
const { expandImage } = await import(base + 'src/fw/expand.mjs');
const { loadBlock } = await import(base + 'bin/run.mjs');
const N = await import(base + 'src/lab/nav.mjs');
const MM = await import(base + 'src/lab/menu.mjs');
const { createHash } = await import('node:crypto');
const fs = await import('node:fs');

const [mainFile] = process.argv.slice(2);
const env = { rom: expandImage(new Uint8Array(fs.readFileSync(mainFile))), resBlock: loadBlock(), createHash };
const nav = new N.NavSession(env, { lang: 'en', device: 'tft', u1: 'skip', start: null, seed: null, open_menu: false });
nav.enter();
const lab = nav.lab;
const MAP_VALUE = 0x503c5ca7;
const rawSet = (id, raw) => lab.call(MM.API_SET, { d0: id, d1: raw }, null, null, 10000).d0;
const mapValue = (id, value) => lab.call(MAP_VALUE, { d0: id, d1: value }, null, null, 10000).d0 >>> 0;

console.log('before', nav.get(111));
for (const value of [54, 55, 56, 57, 58, 59]) {
  try {
    const raw = mapValue(111, value);
    console.log('value', value, '-> raw', raw);
    const rc = rawSet(111, raw);
    console.log('  set rc', rc, 'readback', nav.get(111));
  } catch (e) {
    console.log('value', value, 'ERROR', String(e.message).slice(0, 180));
  }
}
process.exit(0);
