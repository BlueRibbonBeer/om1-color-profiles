// Print the shape of om-emu's model registry: which models exist, their top-level keys and
// the scalar header fields. Run inside WSL:  node /mnt/c/.../e147port-tools/modelkeys.mjs
const base = '/root/om-emu/emu/src/fw/';
const m = await import(base + 'models.mjs');
const M = m.MODELS ?? m.default;
console.log('exports:', Object.keys(m).join(','));
for (const k of Object.keys(M)) {
  const e = M[k];
  const head = {};
  for (const [kk, v] of Object.entries(e)) {
    if (v === null || ['string', 'number', 'boolean'].includes(typeof v)) head[kk] = v;
  }
  console.log(`== ${k}: keys(${Object.keys(e).length}) = ${Object.keys(e).join(',')}`);
  console.log('   scalars:', JSON.stringify(head).slice(0, 900));
}
