// Boot a PLAY session (the camera application's own start, as the play server runs it) with write
// watchpoints armed before the boot, to catch the code that fills picture-mode tables at start-up.
//   OM_FW_DIR=/root/fw OM_EMU_MODEL=E14P node <an ext4 path, e.g. /root/p0>/playwatch.mjs
const base = '/root/om-emu/emu/';
const { loadImage, loadBlock, createHash } = await import(base + 'checks/lib/env.mjs');
const { PlaySession } = await import(base + 'src/lab/play.mjs');
const { Debugger } = await import(base + 'src/debug/debugger.mjs');
const env = { rom: loadImage(), resBlock: loadBlock(), createHash };

const RANGES = [
  [0x615182ec, 480, 'ptbl-label'], [0x61518670, 480, 'ptbl-iconA'], [0x615189ec, 480, 'ptbl-iconB'],
  [0x614edb30, 540, 'page1'], [0x614fe7f0, 800, 'pm-carousel'], [0x61506c28, 800, 'scp-carousel'],
  [0x6151c2b4, 536, 'lbl1'], [0x6151efa4, 536, 'lbl2'], [0x615765f4, 536, 'lbl3'], [0x61601d10, 328, 'lbl4'],
];
class Watched extends PlaySession {
  lab_created(lab) {
    super.lab_created(lab);
    this.dbg = Debugger.attach(lab.sim, { lab, routed: false });
    this.dbg.watch(RANGES.map(([a, n], i) => ({ id: i, addr: a, len: n, kind: 'w', action: 'log' })));
  }
}
const s = new Watched(env, { opts: { start: 'menu', us_clock: 'lab', bgdraw: true, mutant: null, a15: 'auto', hdmi: 'off', audio: 'auto' },
  lang: 'en', device: 'tft', start: [1, 2, 1], out: '/tmp/pw/shots', tag: 'play', a15: false });
try {
  s.enter();
} catch (e) {
  console.log('enter error', String(e && e.stack || e).slice(0, 600));
}
const entries = s.dbg.watchLog();          // Debugger.watchLog() answers the entries themselves
console.log('entries', entries.length);
for (const e of entries.slice(0, 400)) {
  const r = RANGES.find(([a, n]) => e.hit >= a && e.hit < a + n);
  console.log('id', e.id, (r ? r[2] : '?').padEnd(11), 'hit', e.hit.toString(16), 'addr', e.addr.toString(16), 'size', e.size, 'dir', e.dir,
    'value', (e.value >>> 0).toString(16), 'pc', e.pc.toString(16), 'insns', e.insns);
}
// what the label column holds after the boot
const rd = (a, n) => { const b = new Uint8Array(n); s.lab.sim.readInto ? s.lab.sim.readInto(a, b) : b.set(s.lab.sim.read(a, n)); return b; };
const t = s.lab.sim.read(0x615182ec, 12 * 6);
console.log('ptbl-label rows 0..5 after boot:', Array.from(t).map((x) => x.toString(16).padStart(2, '0')).join(' '));
process.exit(0);
