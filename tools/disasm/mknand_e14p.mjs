// Build the E14P NAND extract from the port firmware's own .BIN container.
// Run with OM_EMU_MODEL=E14P: node mknand_e14p.mjs <container.BIN>
import fs from 'node:fs';
import { createHash } from 'node:crypto';

const [bin] = process.argv.slice(2);
const base = '/root/om-emu/emu/';
const { labFirmware } = await import(base + 'src/fw/labfw.mjs');
const { nandSourceAsync, nandExtract, encodeExtract } = await import(base + 'src/fw/nand.mjs');

const fd = fs.openSync(bin, 'r');
const size = fs.fstatSync(fd).size;
const read = (off, len) => {
  const b = new Uint8Array(len);
  const n = fs.readSync(fd, b, 0, len, off);
  return n === len ? b : b.subarray(0, n);
};

const lab = await labFirmware(read, size, createHash);
console.log('labFirmware ok: res_load', lab.res_load.toString(16),
  '| rom_sha256', lab.rom_sha256.slice(0, 8), '| res_sha256', lab.res_sha256.slice(0, 8));

const src = nandSourceAsync(read, lab.blocks);
const bytes = encodeExtract(await nandExtract(src.areas, src.read, { skip: [lab.res_load] }));
const sha = createHash('sha256').update(bytes).digest('hex');
fs.writeFileSync(base + '../unpacked/E14P/OLY_E_14P_9999_0000_0000.BIN.nand.bin', bytes);
console.log('extract written:', bytes.length, 'bytes | sha256:', sha);
