// Print the `board` facts of selected om-emu models compactly (pin numbers and the like).
//   node modelboard.mjs E143 E14P E147
const base = '/root/om-emu/emu/src/fw/';
const { MODELS } = await import(base + 'models.mjs');
const short = (v, depth = 0) => {
  if (v === null || typeof v !== 'object') return JSON.stringify(v);
  if (Array.isArray(v)) return '[' + v.map((x) => short(x, depth + 1)).join(', ') + ']';
  return '{' + Object.entries(v).map(([k, x]) => `${k}: ${short(x, depth + 1)}`).join(', ') + '}';
};
for (const k of process.argv.slice(2)) {
  const e = MODELS[k];
  if (!e) { console.log(k, '(no such model)'); continue; }
  console.log(`== ${k} (${e.name}): board keys = ${Object.keys(e.board || {}).join(', ')}`);
  for (const [kk, v] of Object.entries(e.board || {})) {
    if (kk === 'gio_keys' && v && v.pins) {
      console.log(`   gio_keys: ${v.pins.length} pins: ` + v.pins.map((p) => `pin ${p.pin}(irq ${p.irq}, bits ${p.bits.join('|')}${p.shared ? ', shared' : ''})`).join('; '));
      const rest = Object.entries(v).filter(([x]) => x !== 'pins');
      for (const [x, y] of rest) console.log(`   gio_keys.${x}: ${short(y)}`);
    } else {
      console.log(`   ${kk}: ${short(v).slice(0, 900)}`);
    }
  }
}
