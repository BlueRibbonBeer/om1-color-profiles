// Print the SCPU-related facts of selected om-emu models (scpu_lle = image run in low-level emulation).
const base = '/root/om-emu/emu/src/fw/';
const { MODELS } = await import(base + 'models.mjs');
const short = (v) => JSON.stringify(v);
for (const k of process.argv.slice(2)) {
  const e = MODELS[k];
  if (!e) { console.log(k, '(no such model)'); continue; }
  for (const f of ['scpu_lle', 'scpu', 'scpu_port', 'chain_sleeps', 'g4set', 'board']) {
    if (e[f] !== undefined) console.log(`${k}.${f} = ${short(e[f]).slice(0, 1500)}`);
  }
}
