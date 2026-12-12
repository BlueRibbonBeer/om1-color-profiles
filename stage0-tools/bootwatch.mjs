// stage 0 (read-only on the firmware): boot a PLAY session with read/write watchpoints armed BEFORE the boot, on the
// candidate code caves inside what the camera's boot loads, to see whether anything touches them while the camera
// application starts.  (Writes made by the lab's own memcpy stand-ins do not pass the CPU watchpoints: PITFALLS #28.)
//   cd /root/s0 && OM_FW_DIR=/root/fw OM_EMU_MODEL=E14P node bootwatch.mjs
const base = '/root/om-emu/emu/';
const { loadImage, loadBlock, createHash } = await import(base + 'checks/lib/env.mjs');
const { PlaySession } = await import(base + 'src/lab/play.mjs');
const { Debugger } = await import(base + 'src/debug/debugger.mjs');
const env = { rom: loadImage(), resBlock: loadBlock(), createHash };
const RANGES = [
  [0x6030f05b, 1349, 'cave sec1 pad'], [0x603106e0, 3776, 'cave sec1 data'], [0x61606368, 716, 'cave sec7'], [0x60047808, 2040, 'cave head'],
];
class Watched extends PlaySession {
  lab_created(lab) {
    super.lab_created(lab);
    this.dbg = Debugger.attach(lab.sim, { lab, routed: false });
    // Debugger.watch() takes lo / hi (or lo + len): with addr / len it silently watches address 0..len
    this.dbg.watch(RANGES.map(([a, n], i) => ({ id: i, lo: a, hi: a + n, kind: 'rw', action: 'log' })));
  }
}
const s = new Watched(env, { opts: { start: 'menu', us_clock: 'lab', bgdraw: true, mutant: null, a15: 'auto', hdmi: 'off', audio: 'auto' },
  lang: 'en', device: 'tft', start: [1, 2, 1], out: '/tmp/s0bw/shots', tag: 'play', a15: false });
try { s.enter(); } catch (e) { console.log('enter error', String(e && e.stack || e).slice(0, 600)); }
const entries = s.dbg.watchLog();
console.log('watch entries during boot and bring-up:', entries.length);
const count = {};
for (const e of entries) { const r = RANGES.find(([a, n]) => e.addr >= a && e.addr < a + n); const k = (r ? r[2] : '?') + ' ' + (e.dir === 'r' || e.dir === 1 ? 'read' : 'write'); count[k] = (count[k] || 0) + 1; }
console.log(JSON.stringify(count));
for (const e of entries.slice(0, 20)) console.log('  id', e.id, 'addr', e.addr.toString(16), 'size', e.size, 'dir', e.dir, 'pc', e.pc.toString(16));
for (const [a, n, name] of RANGES) { const b = new Uint8Array(n); b.set(s.lab.sim.read(a, n)); let ff = 0; for (const x of b) if (x === 0xff) ff++; console.log(name, '0x' + a.toString(16), 'after boot:', ff + '/' + n, 'bytes are 0xFF'); }
process.exit(0);
