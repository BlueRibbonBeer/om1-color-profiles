// Print the res_nand / board / scpu facts of the OM-1 family models, to see what the E146-on-E143 port
// model (E14P) changed against its stock model (E146). Run in WSL:
//   node /mnt/c/Users/Administrator/Desktop/OMS/e147port-tools/modelfacts.mjs [KEY...]
const base = '/root/om-emu/emu/src/fw/';
const { MODELS } = await import(base + 'models.mjs');
const keys = process.argv.slice(2);
const want = keys.length ? keys : ['res_nand', 'board'];
const short = (v) => JSON.stringify(v, null, 1).split('\n').filter((l) => !/^\s*\/\//.test(l)).join('\n');
for (const k of want) {
  console.log(`################ ${k}`);
  for (const m of ['E143', 'E146', 'E14P', 'E147']) {
    const e = MODELS[m];
    if (!e) continue;
    const v = k.split('.').reduce((o, p) => (o == null ? undefined : o[p]), e);
    console.log(`--- ${m}: ${v === undefined ? '(none)' : short(v)}`);
  }
}
