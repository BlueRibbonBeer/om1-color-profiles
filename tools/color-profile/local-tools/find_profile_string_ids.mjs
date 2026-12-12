// Locate Color/Monochrome Profile strings in one model's English resource table.
const base = '/root/om-emu/emu/';
const { loadImage, loadBlock } = await import(base + 'checks/lib/env.mjs');
const R = await import(base + 'src/lab/resources.mjs');
const image = loadImage(), block = loadBlock();
const en = R.languages(image, block).find((e) => e.lang === 'en');
if (!en) throw new Error('no English resource table');
const table = new R.StringTable(en.strings_record, R.raw_record(en.strings_record, block));
for (let id = 0; id < table.count; id++) {
  const text = table.text(id);
  if (/Color Profile [1-3]|Mono(?:chrome)? Profile [1-3]|All colors|Single color/i.test(text)) {
    console.log(id, JSON.stringify(text));
  }
}
