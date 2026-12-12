// Dump the English string table of the E14P model's resource block (id <tab> text), and the
// picture-mode labels on stdout. Run from ext4 with OM_EMU_MODEL=E14P:
//   node <an ext4 path, e.g. /root/p0>/strings.mjs <out.tsv>
import fs from 'node:fs';
const base = '/root/om-emu/emu/';
const { loadImage, loadBlock } = await import(base + 'checks/lib/env.mjs');
const R = await import(base + 'src/lab/resources.mjs');
const image = loadImage(), block = loadBlock();
const langs = R.languages(image, block);
const en = langs.find((e) => e.lang === 'en');
const out = [];
for (const id of [0x91, 0x679, 0x67a, 0x67d, 0xb7, 0xb0, 0x5f, 0xb35, 0x4f6, 0xa75, 0xa76, 0x44, 0xa77, 0xa78, 0x41,
  0xa79, 0xa7a, 0xa7b, 0xa7c, 0xa7d, 0xa7e, 0xa7f, 0xa80, 0xa81, 0x3f, 0xa82, 0xa83, 0xa84, 0xa85, 0xa86, 0xa87,
  0xa88, 0xa89, 0xa8a, 0xa8b, 0xa8c, 0xa8d, 0xcde, 0xcdf, 0xd11, 0xf06, 0xeed, 0x122d, 0x70, 0x1052, 0x6e, 0x104f,
  0x104d, 0x104e, 0xf5a, 0x104a, 0x104b, 0x1243, 0x16a, 0x16b, 0x16c, 0x16d, 0x16e, 0x16f, 0x170, 0x1d3, 0x251, 0x291, 0x293, 0x58e]) {
  out.push('0x' + id.toString(16) + '\t' + JSON.stringify(en ? new R.StringTable(en.strings_record, R.raw_record(en.strings_record, block)).text(id) : null));
}
if (en) {
  const table = new R.StringTable(en.strings_record, R.raw_record(en.strings_record, block));
  const lines = [];
  for (let id = 0; id < table.count; id++) lines.push(id + '\t0x' + id.toString(16) + '\t' + JSON.stringify(table.text(id)));
  fs.writeFileSync(process.argv[2], lines.join(String.fromCharCode(10)) + String.fromCharCode(10));
  console.log('strings:', table.count, 'languages:', langs.map((e) => e.lang).join(','));
}
console.log(out.join(String.fromCharCode(10)));
