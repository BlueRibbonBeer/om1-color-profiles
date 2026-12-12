// Dump a body's setting names (block 2, flags 0x0106) with the emulator's own reader.
//   node names.mjs <firmware.BIN> <out.txt>      (run from /root/om-emu/emu)
import fs from 'node:fs';
import { walkBytes, decodeBlock } from '/root/om-emu/emu/src/fw/olyfw.mjs';
import { nameTable, readNames } from '/root/om-emu/emu/src/fw/setnames.mjs';
const u8 = new Uint8Array(fs.readFileSync(process.argv[2]));
const b = walkBytes(u8).blocks.find((x) => x.typ === 'OE' && x.flags === 0x0106);
if (!b) { console.log('no block 0x0106'); process.exit(1); }
const { data } = decodeBlock(u8.subarray(b.off, b.off + 64 + b.len), b);
const names = readNames(data, nameTable(data));
fs.writeFileSync(process.argv[3], names.map((n, i) => i + ' ' + n).join('\n'));
console.log('names:', names.length);
