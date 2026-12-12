#!/usr/bin/env python3
"""Minimal MN10300/AM33 linear disassembler, mirroring om-emu's insnLength()/decode()
(src/core/cpu.mjs, src/core/interp.mjs). Covers the opcode subset this firmware's
focus-stacking routines use; unknown forms print raw bytes with the table length.
"""
import struct, sys

def s8(v): return v - 0x100 if v & 0x80 else v
def s16(v): return v - 0x10000 if v & 0x8000 else v

def insn_length(mem, pc):
    op = mem[pc]
    if op <= 0x0f: return 3 if op & 3 else 1
    if op <= 0x1f: return 1
    if op <= 0x23 or (0x28 <= op <= 0x2b): return 2
    if op <= 0x3b: return 3
    if op <= 0x3f: return 1
    if op <= 0x4f: return 2 if (op & 3) >= 2 else 1
    if op <= 0x57: return 1
    if op <= 0x5f: return 2
    if op <= 0x7f: return 1
    if op <= 0xbf: return 2 if ((op >> 2) & 3) == (op & 3) else 1
    if op <= 0xca: return 2
    if op == 0xcb: return 1
    if op == 0xcc: return 3
    if op == 0xcd: return 5
    if op in (0xce, 0xcf): return 2
    if op == 0xdc: return 5
    if op == 0xdd: return 7
    if op in (0xde, 0xdf): return 3
    if op == 0xf7: return 1
    if op in (0xf8, 0xf9): return 3
    if op in (0xfa, 0xfb): return 4
    if op in (0xfc, 0xfd): return 6
    if op == 0xfe: return 5 if mem[pc + 1] & 0x80 else 7
    return 1  # 0xef, 0xff

CC = {0:'lt',1:'ge(!z,gt-ish)',2:'ge',3:'le',4:'cs',5:'hi',6:'cc',7:'ls',8:'eq',9:'ne',10:'vc',11:'vs',12:'pl',13:'mi',14:'.14?',15:'.15?'}

D = ['d0','d1','d2','d3']; A = ['a0','a1','a2','a3']

def one(mem, pc, base):
    """Decode one instruction at pc (offset in mem). Returns (text, length)."""
    op = mem[pc]
    src, dst = (op >> 2) & 3, op & 3
    b1 = mem[pc + 1] if pc + 1 < len(mem) else 0
    n = insn_length(mem, pc)
    imm32 = struct.unpack_from('<I', mem, pc + 2)[0] if pc + 2 + 4 <= len(mem) else 0
    def rt(): return base + pc
    if op <= 0x0f:
        if op & 3 == 0: return (f'clr    {D[src]}', 1)
        return (f'op{op:02x}??  (3-byte form)', 3)
    if 0x10 <= op <= 0x1f:
        m = ['extb','extbu','exth','exthu'][(op - 0x10) >> 2]
        return (f'{m:6s} {D[dst]}', 1)
    if 0x20 <= op <= 0x23: return (f'addi   {s8(b1)}, {A[dst]}', 2)
    if 0x24 <= op <= 0x27: return (f'addi   {s8(b1)}, {D[dst]}', 2)
    if 0x28 <= op <= 0x2b: return (f'movi   0x{struct.unpack_from("<H", mem, pc+1)[0]:04x}, {A[dst]}', 3)
    if 0x2c <= op <= 0x2f: return (f'movi   {s16(struct.unpack_from("<H", mem, pc+1)[0])}, {D[dst]}', 3)
    if 0x30 <= op <= 0x3b: return (f'abs16  op{op:02x} 0x{struct.unpack_from("<H", mem, pc+1)[0]:04x}', 3)
    if 0x3c <= op <= 0x3f: return (f'mov    sp, {A[op&3]}', 1)
    if 0x40 <= op <= 0x4f:
        if dst == 0: return (f'inc    {D[src]}', 1)
        if dst == 1: return (f'inc    {A[src]}', 1)
        m = D if dst == 2 else A
        return (f'{"st" if dst==2 else "st"}sp   {m[src]}, (sp,{b1})', 2)
    if 0x50 <= op <= 0x53: return (f'inc4   {A[dst]}', 1)
    if 0x54 <= op <= 0x57: return (f'asl2   {D[dst]}', 1)
    if 0x58 <= op <= 0x5f:
        m = D if op < 0x5c else A
        return (f'ldsp   {m[dst]}, (sp,{b1})', 2)
    if 0x60 <= op <= 0x6f: return (f'st     {D[src]}, ({A[dst]})', 1)
    if 0x70 <= op <= 0x7f: return (f'ld     {D[src]}, ({A[dst]})', 1)
    if 0x80 <= op <= 0x8f:
        if src == dst: return (f'mov    {b1}, {D[dst]}', 2)
        return (f'mov    {D[src]}, {D[dst]}', 1)
    if 0x90 <= op <= 0x9f:
        if src == dst: return (f'mov    {b1}, {A[dst]}', 2)
        return (f'mov    {A[src]}, {A[dst]}', 1)
    if 0xa0 <= op <= 0xaf:
        if src == dst: return (f'cmp    {b1}, {D[dst]}', 2)
        return (f'cmp    {D[src]}, {D[dst]}', 1)
    if 0xb0 <= op <= 0xbf:
        if src == dst: return (f'cmp    {b1}, {A[dst]}', 2)
        return (f'cmp    {A[src]}, {A[dst]}', 1)
    if 0xc0 <= op <= 0xc9:
        return (f'b{CC[op&15]:4s}   0x{rt()+s8(b1):08x}', 2)
    if op == 0xca: return (f'bra    0x{rt()+s8(b1):08x}', 2)
    if op == 0xcb: return ('nop', 1)
    if op == 0xcc:
        d = s16(struct.unpack_from('<H', mem, pc+1)[0]); return (f'bra    0x{rt()+d:08x}', 3)
    if op == 0xcd:
        d = s16(struct.unpack_from('<H', mem, pc+1)[0])
        return (f'call   0x{rt()+d:08x}, mask={mem[pc+3]:02x}, {mem[pc+4]}', 5)
    if op == 0xce: return (f'ret    mask? {b1:02x}', 2)
    if op == 0xcf: return (f'rets   {b1}', 2)
    if op == 0xdc:
        d = struct.unpack_from('<i', mem, pc+1)[0]
        return (f'jmp    0x{(rt()+d)&0xffffffff:08x}', 5)
    if op == 0xdd:
        d = struct.unpack_from('<i', mem, pc+1)[0]
        return (f'call   0x{(rt()+d)&0xffffffff:08x}, mask={mem[pc+5]:02x}, {mem[pc+6]}', 7)
    if op == 0xde:
        d = s16(struct.unpack_from('<H', mem, pc+1)[0])
        return (f'j{CC[b1&15]:4s}   0x{(rt()+d)&0xffffffff:08x}', 3)
    if op == 0xdf: return (f'ret    mask={mem[pc+1]:02x}, {mem[pc+2]}', 3)
    if op == 0xf0:
        s, d = (b1 >> 2) & 3, b1 & 3
        m = {0x00:f'mov    ({A[s]}), {A[d]}',0x10:f'mov    {A[s]}, ({A[d]})',
             0x40:f'movbu  ({A[s]}), {D[d]}',0x50:f'movbu  {D[s]}, ({A[d]})',
             0x60:f'movhu  ({A[s]}), {D[d]}',0x70:f'movhu  {D[s]}, ({A[d]})'}
        if b1 & 0xf0 in m: return (m[b1 & 0xf0], 2)
        return (f'f0 {b1:02x}   ?', 2)
    if op == 0xf1:
        s, d = (b1 >> 2) & 3, b1 & 3
        m = {0x00:f'sub    {D[s]}, {D[d]}',0x10:f'sub    {A[s]}, {D[d]}',0x20:f'sub    {D[s]}, {A[d]}',0x30:f'sub    {A[s]}, {A[d]}',
             0x50:f'add    {A[s]}, {D[d]}',0x60:f'add    {D[s]}, {A[d]}',0x70:f'add    {A[s]}, {A[d]}',
             0x90:f'cmp    {A[s]}, {D[d]}',0xa0:f'cmp    {D[s]}, {A[d]}',0xd0:f'mov    {A[s]}, {D[d]}',0xe0:f'mov    {D[s]}, {A[d]}'}
        if b1 & 0xf0 in m: return (m[b1 & 0xf0], 2)
        return (f'f1 {b1:02x}   ?', 2)
    if op == 0xf2:
        s, d = (b1 >> 2) & 3, b1 & 3
        m = {0:f'and    {D[s]}, {D[d]}',1:f'or     {D[s]}, {D[d]}',2:f'xor    {D[s]}, {D[d]}'}
        if b1 >> 4 in m: return (m[b1 >> 4], 2)
        return (f'f2 {b1:02x}   ?', 2)
    if op in (0xf8, 0xfa, 0xfc):
        w = {0xf8:1, 0xfa:2, 0xfc:4}[op]
        v = int.from_bytes(mem[pc+2:pc+2+w], 'little')
        sv = s8(v) if w == 1 else s16(v) if w == 2 else v
        s, d = (b1 >> 2) & 3, b1 & 3
        if b1 < 0x80:
            mw = 4 if b1 < 0x40 else 1 if b1 < 0x60 else 2
            isA = (b1 & 0xe0) == 0x20
            op2 = 'st' if b1 & 0x10 else 'ld'
            reg_s = A if (isA or (op2=='st' and mw==4 and False)) else D
            # loads: D or A dest by (b1&0xe0): 0x00 d32, 0x10 st d32? follow interp: isA when (b1&0xe0)==0x20
            src_r = A[s] if isA else D[s]
            dst_r = A[d] if isA else D[d]
            sz = {4:'', 1:'bu', 2:'hu'}[mw]
            if op2 == 'st': return (f'mov{sz:2s}  {src_r}, ({sv},{dst_r})', n)
            return (f'mov{sz:2s}  {dst_r}, ({sv},{src_r})', n)
        if 0x90 <= b1 < 0xa0: return (f'stspX  s{s} p{b1&3} {v}', n)
        if 0xb0 <= b1 < 0xc0: return (f'ldspX  d{d} p{b1:02x} {v}', n)
        if op != 0xf8 and b1 >= 0xc0:
            hi = b1 & 0xfc
            if hi == 0xc0: return (f'addi   {sv}, {D[d]}', n)
            if hi == 0xc8: return (f'cmpi   {sv}, {D[d]}', n)
            if hi == 0xd0: return (f'addi   {sv}, {A[d]}', n)
            if hi == 0xd8: return (f'cmpi   0x{v:x}, {A[d]}', n)
            if hi == 0xe0: return (f'andi   0x{v:x}, {D[d]}', n)
            if hi == 0xe4: return (f'ori    0x{v:x}, {D[d]}', n)
            if hi == 0xe8: return (f'xori   0x{v:x}, {D[d]}', n)
            if hi == 0xcc and op == 0xfc: return (f'mov    0x{v:08x}, {D[d]}', n)
            if hi == 0xc4 and op == 0xfc: return (f'subi   {sv}, {D[d]}', n)
            if hi == 0xd4 and op == 0xfc: return (f'subi   {sv}, {A[d]}', n)
            if hi == 0xdc and op == 0xfc: return (f'mov    0x{v:08x}, {A[d]}', n)
            if hi == 0xfc and b1 == 0xfe: return (f'add    {sv}, sp', n)
        if op == 0xf8 and b1 == 0xfe: return (f'add    {sv}, sp', n)
        if op == 0xf8 and 0xe0 <= b1 <= 0xe7: return (f'and/or i 0x{v:x}, {D[d]}', n)
        if op == 0xf8 and 0xec <= b1 <= 0xef: return (f'btsti  0x{v:x}, {D[d]}', n)
        return (f'{op:02x} {b1:02x}   ? {mem[pc:pc+n].hex()}', n)
    if op in (0xf9, 0xfb, 0xfd):
        return (f'{op:02x} {b1:02x}   muli? {mem[pc:pc+n].hex()}', n)
    if op == 0xfe:
        return (f'fe..   {mem[pc:pc+n].hex()}', n)
    return (f'{op:02x}      ? {mem[pc:pc+min(n,7)].hex()}', n)

def disasm(mem, base, start, count, back=False):
    pc = start - base
    out = []
    while len(out) < count and 0 <= pc < len(mem):
        try:
            text, n = one(mem, pc, base)
        except Exception as e:
            text, n = f'ERR {e}', 1
        out.append((base + pc, mem[pc:pc+n], text))
        pc += n
    return out

if __name__ == '__main__':
    path, start_rt, count, base = sys.argv[1], int(sys.argv[2], 16), int(sys.argv[3]), 0x60021020
    mem = open(path, 'rb').read()
    for addr, raw, text in disasm(mem, base, start_rt, count):
        print(f'{addr:08x}  {raw.hex():16s} {text}')
