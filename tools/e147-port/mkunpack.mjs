// Unpack the E147-on-E143 port container the way om-emu's provisioner would (host/firmware.mjs), into a
// directory of its own, and write the digests a run needs in an env file.
// Run inside WSL:
//   node /mnt/c/Users/Administrator/Desktop/OMS/e147port-tools/mkunpack.mjs <container.BIN> <model3>
// <model3> is the three characters after "OLY_E_" in om-emu's file names: for the port use 14Q, which gives
// OLY_E_14Q_1900_0000_0000.BIN in unpacked/E14Q/ (the version comes from the container's own main head).
// Writes there: .blk00000000.OE.0100.bin (main), .blk02000000.OE.0101.bin (resources),
// .nand.bin (the NAND extract, src/fw/nand.mjs nandExtract) and /root/p3/e147port-model.env
// (BIN, ROM_SHA, NAND_SHA, RES_SHA) for wsl_play_start.sh.
import fs from 'node:fs';
import { createHash } from 'node:crypto';

const base = '/root/om-emu/emu/';
const { labBlocks } = await import(base + 'src/fw/olyfw.mjs');
const { nandSourceAsync, nandExtract, encodeExtract } = await import(base + 'src/fw/nand.mjs');
const { resPrefix } = await import(base + 'src/fw/resprefix.mjs');
const sha = (b) => createHash('sha256').update(b).digest('hex');

const [bin, model3 = '14Q'] = process.argv.slice(2);
if (!bin) { process.stderr.write('usage: mkunpack.mjs <container.BIN> [model3]\n'); process.exit(2); }
const fd = fs.openSync(bin, 'r');
const size = fs.fstatSync(fd).size;
const read = (off, len) => {
  const b = new Uint8Array(len);
  const n = fs.readSync(fd, b, 0, len, off);
  return n === len ? b : b.subarray(0, n);
};
const blocks = await labBlocks(read, size);          // { rom, res, blocks }
const head = read(0, 32);                            // the main block's head: model at 2, version (BCD) at 0x10
const model = ((head[2] << 8) | head[3]).toString(16).padStart(4, '0');   // "14 30" = 0x1430
const ver = (head[0x10] | (head[0x11] << 8)).toString(16).toUpperCase().padStart(4, '0');
const name = `OLY_E_${model3}_${ver}_0000_0000.BIN`;
const dir = `${base}../unpacked/E${model3}/`;
fs.mkdirSync(dir, { recursive: true });
const src = nandSourceAsync(read, blocks.blocks);
const extract = encodeExtract(await nandExtract(src.areas, src.read, { skip: [blocks.res.block.load] }));
const files = [
  [`${dir}${name}.blk00000000.OE.0100.bin`, blocks.rom.data],
  [`${dir}${name}.blk02000000.OE.0101.bin`, blocks.res.data],
  [`${dir}${name}.nand.bin`, extract],
];
for (const [f, data] of files) {
  fs.writeFileSync(f, data);
  fs.chmodSync(f, 0o644);
}
const romSha = sha(blocks.rom.data);
const resSha = sha(resPrefix(blocks.res.data, { load: blocks.res.block.load }));
const nandSha = sha(extract);
fs.mkdirSync('/root/p3', { recursive: true });
fs.writeFileSync('/root/p3/e147port-model.env', `BIN=${name}\nROM_SHA=${romSha}\nNAND_SHA=${nandSha}\nRES_SHA=${resSha}\n`);
fs.closeSync(fd);
console.log(`container ${bin} (${size} bytes): main head model ${model}, version ${ver}`);
for (const [f, data] of files) console.log(`wrote ${f} (${data.length} bytes)`);
console.log(`rom_sha256  ${romSha}\nres_sha256  ${resSha}\nnand sha256 ${nandSha}`);
