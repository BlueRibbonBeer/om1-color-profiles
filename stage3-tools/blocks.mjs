// Write every block's descrambled body of a firmware .BIN to <outdir>/blk_<flags-hex>.bin
//   node blocks.mjs <firmware.BIN> <outdir>
import fs from 'node:fs';
import path from 'node:path';
import { walkBytes, decodeBlock } from '/root/om-emu/emu/src/fw/olyfw.mjs';
const u8 = new Uint8Array(fs.readFileSync(process.argv[2]));
const out = process.argv[3];
for (const b of walkBytes(u8).blocks) {
  if (b.error) continue;
  const { data, cksum_ok } = decodeBlock(u8.subarray(b.off, b.off + 64 + b.len), b);
  const f = path.join(out, 'blk_' + b.flags.toString(16).padStart(4, '0') + '.bin');
  if (!fs.existsSync(f)) fs.writeFileSync(f, data);
  console.log('blk ' + b.typ + ' flags=0x' + b.flags.toString(16).padStart(4, '0') + ' len=' + b.len + ' cksum_ok=' + cksum_ok);
}
