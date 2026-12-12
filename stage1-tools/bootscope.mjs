// stage 1 (read-only on the firmware): a headless PLAY session of a patched main block, with execution probes armed
// BEFORE the boot, to see whether the picture-mode refresh and the stage 1 hook run while the camera application starts,
// and what picture mode they see.  Run in WSL from ext4 with Node 26 (one headless session is about 1 GB):
//   MAIN=/root/fw/e14p-cp3a-main.bin [NV=/root/s0/some-nvram-copy.json] node bootscope.mjs
const base = '/root/om-emu/emu/';
const { loadImage, loadBlock, createHash, patchedFirmware, overlayPatches } = await import(base + 'checks/lib/env.mjs');
const { PlaySession } = await import(base + 'src/lab/play.mjs');
const { Debugger } = await import(base + 'src/debug/debugger.mjs');
const { fileNvram } = await import(base + 'host/nvram.mjs');
const fw = patchedFirmware(overlayPatches({ main: process.env.MAIN }), { resource: true });
const env = { rom: fw.rom, resBlock: fw.resBlock, createHash, ...(process.env.NV ? { nvram: fileNvram(process.env.NV) } : {}) };
const P = { 0x6030f05c: 'hook entry', 0x6030f071: 'hook: after get(111)', 0x603f60a8: 'refresh entry', 0x603f6818: 'caller entry' };
const hits = [];
class Probed extends PlaySession {
  lab_created(lab) {
    super.lab_created(lab);
    this.dbg = Debugger.attach(lab.sim, { lab, routed: false });
    this.dbg.probes({ pcs: Object.keys(P).map((x) => Number(x)) }, (h) => { if (hits.length < 4000) hits.push(h); });
  }
}
const s = new Probed(env, { opts: { start: 'menu', us_clock: 'lab', bgdraw: true, mutant: null, a15: 'auto', hdmi: 'off', audio: 'auto' },
  lang: 'en', device: 'tft', start: [1, 2, 1], out: '/tmp/s1bs/shots', tag: 'play', a15: false });
try { s.enter(); } catch (e) { console.log('enter error', String(e && e.stack || e).slice(0, 600)); }
const t0 = hits.length ? hits[0].lab_ns : 0;
const count = {};
for (const h of hits) { const k = P[h.pc]; count[k] = (count[k] || 0) + 1; }
console.log('probes during boot and bring-up:', JSON.stringify(count));
let shown = 0, last = null;
for (const h of hits) {
  const r = h.regs, g = (k) => (typeof r[k] === 'number' ? r[k] : parseInt(r[k], 16)) >>> 0;
  const k = P[h.pc];
  let key;
  if (k === 'caller entry') key = 'caller(d0=' + g('d0') + ')';
  else if (k === 'refresh entry') key = 'refresh(source=' + (g('d0') & 0xff) + ', picture mode=' + (g('d1') & 0xffff) + ')';
  else if (k === 'hook entry') key = null;
  else key = 'hook: get(111) -> ' + ((g('d0') + 54) & 0xffff);
  if (key === null || key === last) continue;
  last = key;
  if (shown++ < 40) console.log('  ' + ((h.lab_ns - t0) / 1e9).toFixed(3).padStart(8) + ' s  ' + key);
}
process.exit(0);
