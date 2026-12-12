#!/usr/bin/env node
// Linear disassembly of the E14P image with om-emu's own ISA tables (authoritative
// lengths and operands, emu/fwmap/isa.mjs). Usage, with OM_EMU_MODEL=E14P:
//   node dis_e14p.mjs <addr> <count> [<addr> <count> ...]
// Addresses are run-time image addresses (0x60021020 base).
import fs from 'node:fs';
const base = '/root/om-emu/emu/';
const isa = await import(base + 'fwmap/isa.mjs');
const img = new Uint8Array(fs.readFileSync('/root/om-emu/unpacked/E14P/OLY_E_14P_9999_0000_0000.BIN.blk00000000.OE.0100.bin'));
const B = 0x60021020;

const D = ['d0', 'd1', 'd2', 'd3'], A = ['a0', 'a1', 'a2', 'a3'];
const CC = ['lt', 'ge', 'gt', 'le', 'cs', 'hi', 'cc', 'ls', 'eq', 'ne', 'vc', 'vs', 'pl', 'mi', 'lsx', 'lsx'];

function text(o, addr) {
  const op = img[o], p = img[o + 1];
  const k = isa.constLoad(img, o);
  if (k) return `mov 0x${(k.v >>> 0).toString(16)},${k.reg}`;
  if (op >= 0xc0 && op <= 0xc9) return `b${CC[op & 15]} 0x${(addr + ((p << 24) >> 24) >>> 0).toString(16)}`;
  if (op === 0xca) return `jmp 0x${(addr + ((p << 24) >> 24) >>> 0).toString(16)}`;
  if (op === 0xcb) return 'nop';
  if (op === 0xcc) return `jmp 0x${(addr + isa.s16(img, o + 1) >>> 0).toString(16)}`;
  if (op === 0xcd) return `call 0x${(addr + isa.s16(img, o + 1) >>> 0).toString(16)}`;
  if (op === 0xdc) return `jmp 0x${(addr + isa.s32(img, o + 1) >>> 0).toString(16)}`;
  if (op === 0xdd) return `call 0x${(addr + isa.s32(img, o + 1) >>> 0).toString(16)}`;
  if (op === 0xde) return `j${CC[p & 15]} 0x${(addr + isa.s16(img, o + 1) >>> 0).toString(16)}`;
  if (op === 0xdf) return `ret [${p.toString(16)}],${img[o + 2]}`;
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
  const ops = isa.operands(img, o).map((x) => `0x${x.toString ? x.toString(16) : x.v.toString(16)}(${x.how})`).join(',');
  return `op ${op.toString(16).padStart(2, '0')} ${p.toString(16).padStart(2, '0')} ${ops}`;
}

const args = process.argv.slice(2);
for (let i = 0; i + 1 < args.length; i += 2) {
  let addr = parseInt(args[i], 16) >>> 0;
  const n = parseInt(args[i + 1], 10);
  console.log(`--- ${addr.toString(16)} x${n} ---`);
  for (let k = 0; k < n; k++) {
    const o = addr - B;
    const len = isa.lengthAt(img, o);
    const d = isa.decode(img, o);
    const raw = Buffer.from(img.slice(o, o + len)).toString('hex');
    console.log(`${addr.toString(16).padStart(8, '0')}  ${raw.padEnd(14)} ${d.valid ? '' : 'INVALID '}${text(o, addr)}`);
    addr = (addr + len) >>> 0;
  }
}
