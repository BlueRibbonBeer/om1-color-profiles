// Check that the Color/Monochrome Profile string ids resolve in every language table.
//   OM_FW_DIR=/root/fw OM_EMU_MODEL=E14P node <an ext4 path, e.g. /root/p0>/strcheck.mjs
const base = '/root/om-emu/emu/';
const { loadImage, loadBlock } = await import(base + 'checks/lib/env.mjs');
const R = await import(base + 'src/lab/resources.mjs');
const image = loadImage(), block = loadBlock();
const IDS = [0x91, 0x679, 0x67a, 0xb7, 0x67d, 0xb0, 0x5f, 0xb35, 0x4f6, 0xd11, 0xabd, 0xabe, 0xabf, 0xac5, 0xac6, 0xac7];
for (const lang of R.languages(image, block)) {
  const t = new R.StringTable(lang.strings_record, R.raw_record(lang.strings_record, block));
  console.log(lang.lang.padEnd(6), 'count', String(t.count).padEnd(5), IDS.map((id) => id.toString(16) + '=' + JSON.stringify(t.text(id))).join(' '));
}
process.exit(0);
