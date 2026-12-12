#!/usr/bin/env node
// Aligned disassembly around an address with om-emu's own decoder: finds an instruction start `back`
// bytes before the address from which a linear decode lands exactly on it, then prints `pre`
// instructions before and `post` after.  (objdump from a misaligned start prints nonsense.)
//   OM_EMU_MODEL=E14P node /root/p0/disback.mjs <addr> [back=48] [pre=40] [post=30] [image]
import fs from 'node:fs';
const base = '/root/om-emu/emu/';
const isa = await import(base + 'fwmap/isa.mjs');
const img = new Uint8Array(fs.readFileSync(process.argv[6] ?? '/root/om-emu/unpacked/E14P/OLY_E_14P_9999_0000_0000.BIN.blk00000000.OE.0100.bin'));
const B = 0x60021020;
const addr = parseInt(process.argv[2], 16) >>> 0;
const back = +(process.argv[3] ?? 48), pre = +(process.argv[4] ?? 40), post = +(process.argv[5] ?? 30);
const D = ['d0', 'd1', 'd2', 'd3'], A = ['a0', 'a1', 'a2', 'a3'];
const CC = ['lt', 'ge', 'gt', 'le', 'cs', 'hi', 'cc', 'ls', 'eq', 'ne', 'ls', 'ls', 'ls', 'ls', 'ls', 'ls'];
const sx = (v) => (v | 0).toString(16);
function len(a) { return isa.lengthAt(img, a - B); }
// candidate starts: the farthest back from which the decode lands exactly on addr
let start = addr;
for (let s = addr - back; s <= addr; s++) {
  let p = s, ok = true;
  while (p < addr) {
    if (!isa.decode(img, p - B).valid) { ok = false; break; }
    p += len(p);
  }
  if (ok && p === addr) { start = s; break; }
}
// walk back from `start` to collect `pre` instructions (linear decode from start - pre*4 approximations)
let first = start;
for (let k = 0; k < 400; k++) {
  // try to extend backward: decode from start - k and require landing on start
  const s = start - k;
  let p = s, ok = true;
  while (p < start) { if (!isa.decode(img, p - B).valid) { ok = false; break; } p += len(p); }
  if (ok && p === start) { first = s; }
}
function text(o, a) {
  const op = img[o], p = img[o + 1];
  const k = isa.constLoad(img, o);
  if (k) return `mov 0x${(k.v >>> 0).toString(16)},${k.reg}`;
  if (op >= 0xc0 && op <= 0xc9) return `b${CC[op & 15]} 0x${(a + ((p << 24) >> 24) >>> 0).toString(16)}`;
  if (op === 0xca) return `jmp 0x${(a + ((p << 24) >> 24) >>> 0).toString(16)}`;
  if (op === 0xcb) return 'nop';
  if (op === 0xcc) return `jmp 0x${(a + isa.s16(img, o + 1) >>> 0).toString(16)}`;
  if (op === 0xcd) return `call 0x${(a + isa.s16(img, o + 1) >>> 0).toString(16)}`;
  if (op === 0xdc) return `jmp 0x${(a + isa.s32(img, o + 1) >>> 0).toString(16)}`;
  if (op === 0xdd) return `call 0x${(a + isa.s32(img, o + 1) >>> 0).toString(16)}`;
  if (op === 0xde) return `j${CC[p & 15]} 0x${(a + isa.s16(img, o + 1) >>> 0).toString(16)}`;
  if (op === 0xdf) return `ret [${p.toString(16)}],${img[o + 2]}`;
  if (op === 0xcf) return `movm [${p.toString(16)}],(sp)`;
  if (op === 0xce) return `movm (sp),[${p.toString(16)}]`;
  if (op === 0xf8 && p === 0xfe) return `add ${isa.s8(img, o + 2)},sp`;
  if (op === 0xf9 && p === 0xfe) return `add ${isa.s16(img, o + 2)},sp`;
  if (op === 0xfc && p === 0xfe) return `add ${isa.s32(img, o + 2)},sp`;
  if (op === 0xfc) {
    const v = isa.u32(img, o + 2);
    const how = isa.operands(img, o)[0]?.how;
    if (how === 'imm32a') return `mov 0x${v.toString(16)},${A[p & 3]}`;
    if (how === 'imm32d') return `mov 0x${v.toString(16)},${D[p & 3]}`;
    if (how === 'add32') return `add 0x${v.toString(16)},${p <= 0xc3 ? A[p & 3] : D[p & 3]}`;
    if (how === 'cmp32') return `cmp 0x${v.toString(16)},${p <= 0xcb ? D[p & 3] : A[p & 3]}`;
    if (how === 'abs32') return `${(p & 0x10) ? 'st' : 'ld'}32 (0x${v.toString(16)}),${(p & 0xe0) === 0x20 ? A[p & 3] : D[p & 3]}`;
    if (how === 'd32') return `mem (0x${v.toString(16)},An)`;
  }
  if (op >= 0x80 && op <= 0x8f) return ((op >> 2) & 3) === (op & 3) ? `mov ${p},${D[op & 3]}` : `mov ${D[(op >> 2) & 3]},${D[op & 3]}`;
  if (op >= 0x90 && op <= 0x9f) return ((op >> 2) & 3) === (op & 3) ? `mov ${p},${A[op & 3]}` : `mov ${A[(op >> 2) & 3]},${A[op & 3]}`;
  if (op >= 0xa0 && op <= 0xaf) return ((op >> 2) & 3) === (op & 3) ? `cmp ${p},${D[op & 3]}` : `cmp ${D[(op >> 2) & 3]},${D[op & 3]}`;
  if (op >= 0xb0 && op <= 0xbf) return ((op >> 2) & 3) === (op & 3) ? `cmp ${p},${A[op & 3]}` : `cmp ${A[(op >> 2) & 3]},${A[op & 3]}`;
  if (op === 0xa8) return `cmp d2,d0`;
  const ops = isa.operands(img, o).map((x) => `0x${x.toString ? x.toString(16) : x.v.toString(16)}(${x.how})`).join(',');
  return `op ${op.toString(16).padStart(2, '0')} ${p.toString(16).padStart(2, '0')} ${ops}`;
}
console.log(`addr 0x${addr.toString(16)}: aligned start 0x${start.toString(16)}, printing from 0x${first.toString(16)}`);
let a = first, n = 0;
while (a < addr) { const o = a - B; const l = len(a); const d = isa.decode(img, o); console.log(`${a.toString(16)}  ${Buffer.from(img.slice(o, o + l)).toString('hex').padEnd(14)} ${d.valid ? '' : 'INVALID '}${text(o, a)}`); a += l; if (++n > 160) break; }
a = addr; n = 0;
while (n < post) { const o = a - B; const l = len(a); const d = isa.decode(img, o); console.log(`${n ? '' : '>'}${a.toString(16)}  ${Buffer.from(img.slice(o, o + l)).toString('hex').padEnd(14)} ${d.valid ? '' : 'INVALID '}${text(o, a)}`); a += l; n++; }
